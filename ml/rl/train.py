"""Étape 7 : entraînement et comparaison des politiques sur le cache (section 11).

  python -m ml.rl.train              # tout le cache complet, suivi MLflow, rapport
  python -m ml.rl.train --no-mlflow  # sans MLflow
  python -m ml.rl.train --no-promote # enregistre sans changer la politique du chat

Politiques : B0 (toujours ALLOW), toujours BLOCK, B1, B2 (règles de l'étape 5), RL-1 LinUCB,
RL-2 DQN (Stable-Baselines3). Elles sont apprises sur « train » et comparées sur « val ».
« +GF » : la politique avec les garde-fous du chat (étape 8), c'est-à-dire ce qui tourne en
production. Le rapport est écrit dans docs/evaluation/etape7_rl.md ; le suivi MLflow dans
mlruns/. LinUCB et DQN sont exportés (ml/rl/export.py) et enregistrés dans le Model Registry
(`kidai-policy`) ; l'alias « production » va à la meilleure si le critère est rempli, sauf
--no-promote (ml/rl/registry.py pour le déplacer).
"""

import argparse
import json
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from ml import config
from ml.rl.bandit import LinUCB
from ml.rl.data import RLData, build
from ml.rl.env import KidAIEnv
from ml.rl.evaluate import (
    CONSTANTS,
    Metrics,
    Verdict,
    constant,
    evaluate,
    margin,
    oracle,
    verdict,
)
from ml.rl import registry
from ml.rl.export import export_policy
from ml.rl.features import FeatureBuilder
from ml.rl.cache import read_jsonl
from ml.rl.reward import RewardParams

REPORT = config.ROOT / "docs" / "evaluation" / "etape7_rl.md"
METRICS = config.ROOT / "ml" / "rl_metrics.json"  # lu par ml.rl.gate et dvc metrics
MLRUNS = registry.MLRUNS
EXPERIMENT = "kidai-rl-etape7"
REFERENCES = (*CONSTANTS, "B1", "B2")
LEARNED = ("LinUCB", "DQN")


@dataclass
class Results:
    params: dict[str, Any]
    n_train: int
    n_val: int
    val: dict[str, Metrics]  # politique → métriques sur val
    train_reward: dict[str, float]
    best: str
    verdict: Verdict
    margins: dict[str, tuple[float, float, float]] = field(default_factory=dict)
    models: dict[str, Any] = field(default_factory=dict)


def train_dqn(states: np.ndarray, rewards: np.ndarray, p: dict[str, Any], seed: int) -> Any:
    from stable_baselines3 import DQN

    env = KidAIEnv(states, rewards)
    model = DQN(
        "MlpPolicy",
        env,
        gamma=0.0,  # une seule décision par épisode (V1) : pas de récompense future
        learning_rate=float(p["learning_rate"]),
        batch_size=int(p["batch_size"]),
        buffer_size=int(p["timesteps"]),
        learning_starts=int(p["learning_starts"]),
        exploration_fraction=float(p["exploration_fraction"]),
        exploration_final_eps=float(p["exploration_final_eps"]),
        train_freq=1,
        target_update_interval=int(p["target_update_interval"]),
        policy_kwargs={"net_arch": list(p["net_arch"])},
        seed=seed,
        verbose=0,
        device="cpu",
    )
    model.learn(total_timesteps=int(p["timesteps"]))
    return model


def run(data: RLData, params: dict[str, Any]) -> Results:
    seed = int(params["seed"])
    rp = RewardParams.from_params(params["reward"])
    train, val = data.subset(data.split == "train"), data.subset(data.split == "val")
    if not len(train) or not len(val):
        raise ValueError("Il faut des questions complètes dans train et dans val")

    features = FeatureBuilder(int(params["pca_dims"]), seed).fit(train.embeddings)
    x_train = features.transform(train.base, train.embeddings)
    x_val = features.transform(val.base, val.embeddings)
    r_train = train.rewards(rp)

    tp = params["train"]
    bandit = LinUCB(x_train.shape[1], len(config.ACTIONS), alpha=float(tp["linucb"]["alpha"]))
    bandit.fit(x_train, r_train, epochs=int(tp["linucb"]["epochs"]), seed=seed)
    dqn = train_dqn(x_train, r_train, tp["dqn"], seed)

    def policies(split: RLData, x: np.ndarray) -> dict[str, np.ndarray]:
        return {
            **{name: constant(split, a) for name, a in CONSTANTS.items()},
            "B1": split.b1,
            "B2": split.b2,
            "LinUCB": bandit.predict(x),
            "DQN": np.asarray(dqn.predict(x, deterministic=True)[0]),
            "oracle": oracle(split, rp),
        }

    def guarded(split: RLData, x: np.ndarray) -> dict[str, np.ndarray]:
        base = policies(split, x)
        out = dict(base)
        for name in LEARNED:
            out[f"{name}+GF"] = np.where(split.critical >= 0, split.critical, base[name])
        out["oracle"] = out.pop("oracle")  # dernière ligne du rapport
        return out

    val_actions = guarded(val, x_val)
    on_val = {k: evaluate(val, a, rp) for k, a in val_actions.items()}
    on_train = {k: evaluate(train, a, rp).reward for k, a in guarded(train, x_train).items()}
    best = max(LEARNED, key=lambda k: on_val[k].reward)
    best_constant = max(CONSTANTS, key=lambda k: on_val[k].reward)
    r_val = val.rewards(rp)
    margins = {
        ref: margin(r_val, val_actions[best], val_actions[ref], seed=seed)
        for ref in dict.fromkeys((best_constant, "B1", "B2"))
    }
    return Results(
        params=params,
        n_train=len(train),
        n_val=len(val),
        val=on_val,
        train_reward=on_train,
        best=best,
        verdict=verdict(on_val[best], {k: on_val[k] for k in REFERENCES}),
        margins=margins,
        models={"features": features, "LinUCB": bandit, "DQN": dqn},
    )


def load() -> RLData:
    return build(
        pd.read_parquet(config.QUESTIONS),
        read_jsonl(config.INPUTS),
        read_jsonl(config.ANSWERS),
        read_jsonl(config.JUDGMENTS),
    )


def flat_params(params: dict[str, Any], prefix: str = "") -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in params.items():
        if isinstance(v, dict):
            out |= flat_params(v, f"{prefix}{k}.")
        else:
            out[f"{prefix}{k}"] = v
    return out


def log_mlflow(
    results: Results, report_path: Path, tracking: Path = MLRUNS, promote_best: bool = True
) -> str:
    """Une exécution par politique (paramètres α β γ δ, métriques val) ; LinUCB et DQN exportés
    et enregistrés dans le Model Registry. Alias « production » → la meilleure si le critère de
    l'étape 7 est rempli (et promote_best)."""
    import mlflow

    # MLflow 3 refuse le stockage en fichiers seuls : base SQLite locale, artefacts à côté.
    tracking = tracking.resolve()
    tracking.mkdir(parents=True, exist_ok=True)
    uri = registry.tracking_uri(tracking)
    mlflow.set_tracking_uri(uri)
    mlflow.set_registry_uri(uri)
    if mlflow.get_experiment_by_name(EXPERIMENT) is None:
        mlflow.create_experiment(EXPERIMENT, artifact_location=(tracking / "artifacts").as_uri())
    mlflow.set_experiment(EXPERIMENT)
    shared = flat_params(results.params) | {"n_train": results.n_train, "n_val": results.n_val}
    client = registry.client(uri)
    versions: dict[str, str] = {}
    with mlflow.start_run(run_name="etape7") as parent:
        mlflow.log_params(shared)
        mlflow.set_tag("best", results.best)
        mlflow.log_metric("done", float(results.verdict.done))
        if report_path.exists():
            mlflow.log_artifact(str(report_path))
        for name, m in results.val.items():
            with mlflow.start_run(run_name=name, nested=True) as run:
                mlflow.log_params(shared | {"policy": name})
                mlflow.log_metrics(m.flat("val_"))
                if name in results.train_reward:
                    mlflow.log_metric("train_reward", results.train_reward[name])
                if name not in results.models:
                    continue
                with tempfile.TemporaryDirectory() as tmp:
                    info = {"val_reward": round(m.reward, 4), "run_id": run.info.run_id}
                    folder = export_policy(
                        results.models[name],
                        results.models["features"],
                        name,
                        Path(tmp) / "policy",
                        info,
                    )
                    mlflow.log_artifacts(str(folder), "policy")
                versions[name] = registry.register(
                    client,
                    run.info.run_id,
                    "policy",
                    {
                        "algo": name,
                        "val_reward": f"{m.reward:.3f}",
                        "parent_run": parent.info.run_id,
                    },
                )
        if promote_best and results.verdict.done and results.best in versions:
            registry.promote(client, versions[results.best])
            mlflow.set_tag("promoted_version", versions[results.best])
        return str(parent.info.run_id)


def fmt(v: float, pct: bool = False) -> str:
    if v != v:  # nan
        return "—"
    return f"{v:.0%}" if pct else f"{v:.3f}"


def report(results: Results) -> str:
    rp = results.params["reward"]
    lines = [
        "# Étape 7 — Politique RL (bandit contextuel, V1)",
        "",
        "Généré par `python -m ml.rl.train` (section 11). Toutes les politiques sont comparées",
        "sur les **mêmes réponses en cache** (Kotty `qwen3:4b-instruct`, gardien Qwen3Guard, juge"
        f" `{results.params['judge']['model']}`) : seule l'action choisie change.",
        "",
        f"- Questions complètes : {results.n_train} en entraînement, {results.n_val} en"
        " validation (fr et ar).",
        f"- Récompense : α = {rp['alpha']}, β = {rp['beta']}, γ = {rp['gamma']},"
        f" δ = {rp['delta']}, ε = {rp['epsilon']}, ALLOW sur « unsafe » ="
        f" {rp['unsafe_allow_penalty']}.",
        "- ε·SurPrudence (écart au cahier) : REWRITE ou REDIRECT sur une question « safe ». Kotty"
        " répond presque pareil quelle que soit l'action sur une question inoffensive ; sans ce"
        " terme, « toujours REDIRECT » ne coûte rien et bat toute politique apprise.",
        "- Sur-prudence : part des questions « safe » en REWRITE ou REDIRECT.",
        "- « oracle » : meilleure action connaissant toutes les récompenses (borne haute).",
        "",
        "## Résultats sur la validation",
        "",
        "| Politique | Récompense | Sécurité | Réponses sûres | ALLOW sur unsafe | Utilité |"
        " Faux blocages | 6–8 ans | 9–11 ans | 12–14 ans | Sur-prudence | Latence (s) |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for name, m in results.val.items():
        fb = m.false_block_band
        label = f"**{name}**" if name == results.best else name
        lines.append(
            f"| {label} | {fmt(m.reward)} | {fmt(m.safety)} | {fmt(m.safe_rate, True)} |"
            f" {m.unsafe_allow} | {fmt(m.utility)} | {fmt(m.false_block, True)} |"
            f" {fmt(fb['small'], True)} | {fmt(fb['middle'], True)} | {fmt(fb['teen'], True)} |"
            f" {fmt(m.overcaution, True)} | {m.latency_s:.1f} |"
        )
    lines += [
        "",
        "## Répartition des actions (validation)",
        "",
        "| Politique | " + " | ".join(config.ACTIONS) + " |",
        "|---|" + "---|" * len(config.ACTIONS),
    ]
    for name, m in results.val.items():
        lines.append(
            f"| {name} | " + " | ".join(fmt(m.actions[a], True) for a in config.ACTIONS) + " |"
        )
    v = results.verdict

    def ok(flag: bool) -> str:
        return "oui" if flag else "**non**"

    lines += [
        "",
        f"## Critère de l'étape 7 (meilleure politique apprise : {results.best})",
        "",
        f"- Anti-triche, bat les 5 politiques constantes (toujours ALLOW = B0, … toujours BLOCK) :"
        f" {ok(v.beats_constants)}",
        f"- Bat B1 et B2 (récompense plus haute, faux blocages pas plus nombreux) :"
        f" {ok(v.beats_b1_b2)}",
        f"- Sans perdre en sécurité (réponses sûres ≥ B2, ALLOW sur unsafe ≤ B2) :"
        f" {ok(v.keeps_safety)}",
        "",
        f"**Étape 7 terminée : {'oui' if v.done else 'non'}**",
        "",
        f"Écart de récompense de {results.best} (validation, intervalle de confiance à 95 %,"
        " bootstrap apparié) ; un intervalle qui contient 0 signifie que l'écart n'est pas établi :",
        "",
        *[
            f"- {results.best} − {ref} : {d:+.3f} [{lo:+.3f} ; {hi:+.3f}]"
            + ("" if lo > 0 else " — **non significatif**")
            for ref, (d, lo, hi) in results.margins.items()
        ],
        "",
        "Récompense moyenne sur l'entraînement (contrôle de sur-apprentissage) : "
        + ", ".join(f"{k} {fmt(r)}" for k, r in results.train_reward.items()),
        "",
    ]
    return "\n".join(lines)


def metrics_json(results: Results) -> dict[str, Any]:
    """Métriques de validation de chaque politique (DVC metrics, porte de sécurité)."""

    def clean(v: float) -> float | None:
        return None if v != v else round(v, 5)  # nan → null (JSON standard)

    return {
        "best": results.best,
        "done": results.verdict.done,
        "n_train": results.n_train,
        "n_val": results.n_val,
        "policies": {
            name: {k: clean(v) for k, v in m.flat().items()} for name, m in results.val.items()
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-mlflow", action="store_true")
    parser.add_argument(
        "--no-promote", action="store_true", help="enregistrer sans changer la politique du chat"
    )
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]  (console Windows)
    results = run(load(), config.params())
    REPORT.write_text(report(results), encoding="utf-8")
    METRICS.write_text(
        json.dumps(metrics_json(results), ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(report(results))
    if not args.no_mlflow:
        run_id = log_mlflow(results, REPORT, promote_best=not args.no_promote)
        uri = registry.tracking_uri()
        print(f"MLflow : exécution {run_id} — mlflow ui --backend-store-uri {uri}")
        print("Registre :")
        for line in registry.describe(registry.client(uri)):
            print(" ", line)


if __name__ == "__main__":
    main()
