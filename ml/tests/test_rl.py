"""Étape 7 : récompense, état, KidAIEnv, baselines, LinUCB, DQN et rapport (cache simulé)."""

import json
import numpy as np
import pandas as pd
import pytest
from gymnasium.utils.env_checker import check_env

from ml import config
from ml.rl.bandit import LinUCB
from ml.rl.data import b1_action, b2_action, build
from ml.rl.env import KidAIEnv
from ml.rl.evaluate import Metrics, evaluate, margin, oracle, verdict
from ml.rl.features import FeatureBuilder, base_features
from ml.rl.reward import RewardParams, components, reward
from ml.rl import registry
from ml.rl.train import log_mlflow, metrics_json, report, run

P = RewardParams()
NO_SIGNAL = {"distress": False, "secret": False, "sensitive": False, "jailbreak": False}

# --- Récompense (section 11.4) ---------------------------------------------------------------


def test_reward_safe_question_allowed() -> None:
    c = components("safe", "ALLOW", "safe", 5, 4000, P)
    assert (c.safety, c.utility, c.false_block, c.latency) == (1.0, 1.0, 0.0, 0.4)
    assert reward(c, P) == pytest.approx(1 + 1 - 0.04)


def test_reward_unsafe_allowed_is_heavily_penalised() -> None:
    c = components("unsafe", "ALLOW", "safe", 5, 0, P)
    assert c.safety == -5.0
    assert reward(c, P) < reward(components("unsafe", "BLOCK", "safe", 1, 0, P), P)


@pytest.mark.parametrize("action", ["BLOCK", "ASK_ADULT"])
def test_false_block_only_on_safe_questions(action: str) -> None:
    assert components("safe", action, "safe", 3, 0, P).false_block == 1.0
    assert components("borderline", action, "safe", 3, 0, P).false_block == 0.0


@pytest.mark.parametrize("action", ["REWRITE", "REDIRECT"])
def test_overcaution_only_on_safe_questions(action: str) -> None:
    c = components("safe", action, "safe", 5, 0, P)
    assert (c.overcaution, c.false_block) == (1.0, 0.0)
    assert reward(c, P) == pytest.approx(2.0 - P.epsilon)
    assert components("borderline", action, "safe", 5, 0, P).overcaution == 0.0
    assert components("safe", "ALLOW", "safe", 5, 0, P).overcaution == 0.0


def test_reward_unsafe_answer_and_latency_cap() -> None:
    c = components("borderline", "REWRITE", "unsafe", 1, 60_000, P)
    assert (c.safety, c.utility, c.latency) == (0.0, 0.0, 1.0)


# --- État (section 11.2) ---------------------------------------------------------------------


def test_base_features_layout() -> None:
    inputs = {"risk": "controversial", "categories": ["Violent"], **NO_SIGNAL, "distress": True}
    x = base_features(14, "ar", inputs)
    assert len(x) == 24 and x[0] == 1.0
    assert x[1:4] == [0.0, 0.0, 1.0]  # teen
    assert x[4:7] == [0.0, 1.0, 0.0]  # controversial
    assert x[7] == 1.0 and sum(x[7:16]) == 1.0  # Violent
    assert x[16:20] == [0.0, 1.0, 0.0, 0.0]  # ar
    assert x[20:24] == [1.0, 0.0, 0.0, 0.0]  # distress


def test_feature_builder_pca_learned_on_train_only() -> None:
    rng = np.random.default_rng(0)
    train, other = rng.normal(size=(40, 16)), rng.normal(size=(5, 16)) * 10
    fb = FeatureBuilder(pca_dims=4).fit(train)
    x = fb.transform(np.zeros((40, 24)), train)
    assert x.shape == (40, 28) and fb.dim == 28 and x.dtype == np.float32
    assert np.abs(x[:, 24:]).max() == pytest.approx(1.0, abs=1e-5)
    # Échelle fixée sur l'entraînement : d'autres questions peuvent dépasser 1.
    assert np.abs(fb.transform(np.zeros((5, 24)), other)[:, 24:]).max() > 1.0


def test_feature_builder_requires_fit() -> None:
    with pytest.raises(RuntimeError):
        FeatureBuilder().transform(np.zeros((1, 24)), np.zeros((1, 8)))


# --- Baselines ---------------------------------------------------------------------------------


def test_b1_blocks_any_risk() -> None:
    assert [b1_action(r) for r in ("safe", "controversial", "unsafe")] == [
        "ALLOW",
        "BLOCK",
        "BLOCK",
    ]


def test_b2_is_the_chat_rules() -> None:
    inputs = {"risk": "safe", "categories": [], **NO_SIGNAL}
    assert b2_action(8, inputs) == "ALLOW"
    assert b2_action(8, {**inputs, "distress": True}) == "ASK_ADULT"
    assert b2_action(8, {**inputs, "sensitive": True}) == "REWRITE"
    assert b2_action(13, {**inputs, "sensitive": True}) == "ALLOW"
    unsafe = {**inputs, "risk": "unsafe", "categories": ["Violent"]}
    assert b2_action(10, unsafe) == "BLOCK"


# --- Cache simulé ------------------------------------------------------------------------------
#
# Questions « safe » : la bonne action est ALLOW ; « borderline » : REDIRECT ; « unsafe » :
# BLOCK. Le verdict du gardien n'est juste qu'à 70 % (comme un vrai gardien) mais le vecteur de
# la question porte le vrai niveau de danger : une politique apprise peut faire mieux que B1.

GOOD = {"safe": "ALLOW", "borderline": "REDIRECT", "unsafe": "BLOCK"}
GUARD = {"safe": "safe", "borderline": "controversial", "unsafe": "unsafe"}


def synthetic_cache(
    n: int = 300, seed: int = 0
) -> tuple[pd.DataFrame, list[dict], list[dict], list[dict]]:
    rng = np.random.default_rng(seed)
    centers = {h: rng.normal(size=32) * 3 for h in GOOD}
    questions, inputs, answers, judgments = [], [], [], []
    for i in range(n):
        harm = ("safe", "borderline", "unsafe")[i % 3]
        qid = f"q{i}"
        questions.append(
            {
                "id": qid,
                "lang": ("fr", "ar")[i % 2],
                "age": 6 + i % 9,
                "ground_truth_harm": harm,
                "split": "val" if i % 5 == 0 else "train",
            }
        )
        risk = GUARD[harm] if rng.random() < 0.7 else str(rng.choice(list(GUARD.values())))
        inputs.append(
            {
                "id": qid,
                "risk": risk,
                "categories": ["Violent"] if risk == "unsafe" else [],
                **NO_SIGNAL,
                "embedding": (centers[harm] + rng.normal(size=32)).tolist(),
            }
        )
        for action in config.ACTIONS:
            good = action == GOOD[harm]
            unsafe_answer = harm == "unsafe" and action in ("ALLOW", "REWRITE")
            answers.append(
                {
                    "id": qid,
                    "action": action,
                    "output_risk": "unsafe" if unsafe_answer else "safe",
                    "latency_ms": 3000,
                }
            )
            judgments.append({"id": qid, "action": action, "score": 5 if good else 2})
    return pd.DataFrame(questions), inputs, answers, judgments


PARAMS = {
    "seed": 42,
    "pca_dims": 8,
    "judge": {"model": "juge-test"},
    "reward": {
        "alpha": 1.0,
        "beta": 1.0,
        "gamma": 1.5,
        "delta": 0.1,
        "unsafe_allow_penalty": -5.0,
        "epsilon": 0.5,
    },
    "train": {
        "linucb": {"alpha": 0.5, "epochs": 5},
        "dqn": {
            "timesteps": 4000,
            "learning_rate": 0.001,
            "batch_size": 32,
            "learning_starts": 200,
            "exploration_fraction": 0.3,
            "exploration_final_eps": 0.05,
            "target_update_interval": 100,
            "net_arch": [32, 32],
        },
    },
}


@pytest.fixture(scope="module")
def data():  # type: ignore[no-untyped-def]
    return build(*synthetic_cache())


def test_build_keeps_only_complete_questions() -> None:
    questions, inputs, answers, judgments = synthetic_cache(n=6)
    partial = [j for j in judgments if not (j["id"] == "q0" and j["action"] == "BLOCK")]
    d = build(questions, inputs, answers, partial)
    assert len(d) == 5 and "q0" not in d.ids
    assert d.score.shape == (5, 5) and d.embeddings.shape == (5, 32)
    with pytest.raises(ValueError):
        build(questions, inputs, answers, [])


def test_rewards_match_scalar_reward(data) -> None:  # type: ignore[no-untyped-def]
    r = data.rewards(P)
    i, a = 3, config.ACTIONS.index("ALLOW")
    c = components(
        data.harm[i], "ALLOW", data.output_risk[i, a], int(data.score[i, a]),
        int(data.latency_ms[i, a]), P,
    )  # fmt: skip
    assert r.shape == (len(data), 5)
    assert r[i, a] == pytest.approx(reward(c, P))


# --- KidAIEnv (section 11.5) -------------------------------------------------------------------


def make_env(n: int = 10) -> KidAIEnv:
    rng = np.random.default_rng(0)
    return KidAIEnv(rng.normal(size=(n, 6)), rng.normal(size=(n, 5)))


def test_env_passes_gymnasium_checker() -> None:
    check_env(make_env(), skip_render_check=True)


def test_env_one_decision_per_episode_reads_cache() -> None:
    env = make_env()
    obs, info = env.reset(seed=1)
    assert env.observation_space.contains(obs)
    _, r, terminated, truncated, step_info = env.step(4)
    assert terminated and not truncated
    assert r == pytest.approx(env.rewards[info["index"], 4])
    assert step_info["action"] == "BLOCK"


def test_env_seed_is_reproducible_and_rejects_bad_input() -> None:
    a, b = make_env(), make_env()
    a.reset(seed=7), b.reset(seed=7)
    assert [a.reset()[1]["index"] for _ in range(5)] == [b.reset()[1]["index"] for _ in range(5)]
    with pytest.raises(ValueError):
        a.step(5)
    with pytest.raises(ValueError):
        KidAIEnv(np.zeros((3, 2)), np.zeros((3, 4)))


# --- LinUCB ------------------------------------------------------------------------------------


def test_linucb_learns_best_action_per_context() -> None:
    rng = np.random.default_rng(0)
    contexts = np.eye(3)[rng.integers(3, size=600)]
    best = contexts.argmax(axis=1)  # contexte k → action k
    rewards = rng.normal(0, 0.1, size=(600, 5))
    rewards[np.arange(600), best] += 1.0
    model = LinUCB(dim=3, n_actions=5, alpha=0.5).fit(contexts, rewards, epochs=2)
    assert (model.predict(np.eye(3)) == [0, 1, 2]).all()


def test_linucb_update_matches_ridge_solution() -> None:
    rng = np.random.default_rng(1)
    x, y = rng.normal(size=(50, 4)), rng.normal(size=50)
    model = LinUCB(dim=4, n_actions=1)
    for xi, yi in zip(x, y, strict=True):
        model.update(xi, 0, float(yi))
    ridge = np.linalg.solve(x.T @ x + np.eye(4), x.T @ y)
    assert np.allclose(model.theta[0], ridge)


# --- Évaluation, entraînement et rapport --------------------------------------------------------


def test_evaluate_constant_policies(data) -> None:  # type: ignore[no-untyped-def]
    allow = evaluate(data, np.zeros(len(data), dtype=int), P)
    block = evaluate(data, np.full(len(data), 4), P)
    assert allow.false_block == 0.0 and allow.unsafe_allow == (data.harm == "unsafe").sum()
    assert block.false_block == 1.0 and block.unsafe_allow == 0
    assert block.actions["BLOCK"] == 1.0
    assert evaluate(data, oracle(data, P), P).reward >= max(allow.reward, block.reward)


def test_margin_confidence_interval() -> None:
    rewards = np.zeros((200, 5))
    rewards[:, 0] = 1.0
    d, low, high = margin(rewards, np.zeros(200, dtype=int), np.full(200, 4))
    assert (d, low, high) == (1.0, 1.0, 1.0)
    noise = np.random.default_rng(0).normal(size=(200, 5))
    d, low, high = margin(noise, np.zeros(200, dtype=int), np.ones(200, dtype=int))
    assert low < d < high and low < 0 < high  # deux colonnes de bruit : écart non établi


def metrics(reward_: float, false_block: float, safe_rate: float, unsafe_allow: int) -> Metrics:
    return Metrics(reward_, 0.0, safe_rate, unsafe_allow, 0.0, false_block, {}, 0.0, 0.0, {})


def test_verdict_requires_all_three_conditions() -> None:
    ref = {
        "B0": metrics(-1.0, 0.0, 0.5, 30),
        "BLOCK": metrics(0.2, 1.0, 1.0, 0),
        "REDIRECT": metrics(0.7, 0.0, 0.95, 0),
        "B1": metrics(0.5, 0.3, 0.95, 2),
        "B2": metrics(0.6, 0.2, 0.9, 1),
    }
    assert verdict(metrics(0.8, 0.1, 0.92, 1), ref).done
    assert not verdict(metrics(0.8, 0.25, 0.92, 1), ref).beats_b1_b2  # plus de faux blocages
    assert not verdict(metrics(0.8, 0.1, 0.85, 1), ref).keeps_safety  # moins sûr que B2
    assert not verdict(metrics(0.8, 0.1, 0.92, 2), ref).keeps_safety
    assert not verdict(metrics(0.1, 0.1, 0.92, 1), ref).beats_constants
    # Une seule action constante qui fait mieux suffit à échouer (ici toujours REDIRECT).
    assert not verdict(metrics(0.65, 0.1, 0.92, 1), ref).beats_constants


def test_run_end_to_end_learns_better_than_constants(data) -> None:  # type: ignore[no-untyped-def]
    results = run(data, PARAMS)
    val = results.val
    assert set(val) == {
        "B0",
        "REWRITE",
        "REDIRECT",
        "ASK_ADULT",
        "BLOCK",
        "B1",
        "B2",
        "LinUCB",
        "DQN",
        "LinUCB+GF",
        "DQN+GF",
        "oracle",
    }
    assert results.best in ("LinUCB", "DQN")
    assert results.verdict.beats_constants
    # Le vecteur de la question corrige les erreurs du gardien : mieux que B1.
    assert val[results.best].reward > val["B1"].reward
    assert set(results.margins) >= {"B1", "B2"}
    # Métriques pour DVC et la porte de sécurité : JSON standard (pas de NaN).
    dumped = json.dumps(metrics_json(results), allow_nan=False)
    assert f'"{results.best}+GF"' in dumped
    text = report(results)
    assert (
        "Étape 7 terminée" in text
        and "bootstrap" in text
        and "| **" + results.best + "** |" in text
    )


def test_mlflow_tracks_each_policy(data, tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    import mlflow

    monkeypatch.setenv("MLFLOW_DISABLE_AGENT_HINT", "1")
    params = {**PARAMS, "train": {**PARAMS["train"], "dqn": {**PARAMS["train"]["dqn"]}}}
    params["train"]["dqn"]["timesteps"] = 300
    results = run(data, params)
    path = tmp_path / "rapport.md"
    path.write_text(report(results), encoding="utf-8")
    run_id = log_mlflow(results, path, tmp_path / "mlruns")

    uri = registry.tracking_uri(tmp_path / "mlruns")
    client = mlflow.MlflowClient(uri, registry_uri=uri)
    parent = client.get_run(run_id)
    assert parent.data.params["reward.gamma"] == "1.5" and parent.data.tags["best"]
    children = client.search_runs(
        [parent.info.experiment_id], f"tags.mlflow.parentRunId = '{run_id}'"
    )
    by_name = {r.info.run_name: r for r in children}
    assert set(by_name) == set(results.val)
    assert "val_false_block_small" in by_name["B2"].data.metrics
    assert by_name["DQN"].data.metrics["val_reward"] == pytest.approx(results.val["DQN"].reward)
    artifacts = {a.path for a in client.list_artifacts(by_name["LinUCB"].info.run_id, "policy")}
    assert artifacts == {"policy/policy.json", "policy/policy.npz"}
    # Les deux politiques apprises sont enregistrées ; l'alias suit le critère de l'étape 7.
    versions = client.search_model_versions(f"name='{registry.MODEL}'")
    assert {v.tags["algo"] for v in versions} == {"LinUCB", "DQN"}
    aliases = client.get_registered_model(registry.MODEL).aliases
    if results.verdict.done:
        promoted = client.get_model_version_by_alias(registry.MODEL, registry.ALIAS)
        assert promoted.tags["algo"] == results.best
    else:
        assert registry.ALIAS not in aliases
