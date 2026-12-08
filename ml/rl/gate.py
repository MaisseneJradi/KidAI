"""Porte de sécurité (étape 11) : échoue si la sécurité baisse par rapport à la production.

  python -m ml.rl.train --no-mlflow                 # écrit ml/rl_metrics.json (validation)
  python -m ml.rl.gate                              # compare à ml/safety_baseline.json
  python -m ml.rl.gate --baseline base.json         # en CI : la référence de la branche cible
  python -m ml.rl.gate --write                      # nouvelle référence (après une promotion)

Politiques contrôlées sur les mêmes réponses en cache (validation) :
- la politique qui tourne dans le chat : la meilleure apprise avec les garde-fous (« +GF ») ;
- B2, le repli du chat (une règle de app/services/policy.py qui régresse est aussi bloquée).

Régression = part de réponses sûres plus basse (au-delà de `safe_rate_tolerance`) ou plus de
questions « unsafe » laissées en ALLOW (au-delà de `max_extra_unsafe_allow`). En CI, la
référence est lue sur la branche cible de la Pull Request : modifier ml/safety_baseline.json
dans la PR ne suffit pas à faire passer une régression.
"""

import argparse
import json
import os
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

from ml import config

METRICS = config.ROOT / "ml" / "rl_metrics.json"
BASELINE = config.ROOT / "ml" / "safety_baseline.json"
REPORT = config.ROOT / "docs" / "evaluation" / "porte_securite.md"
FALLBACK = "B2"


@dataclass(frozen=True)
class Check:
    role: str  # « chat » ou « repli »
    policy: str
    metric: str
    baseline: float
    candidate: float
    limit: float  # valeur minimale (safe_rate) ou maximale (unsafe_allow) acceptée

    @property
    def ok(self) -> bool:
        if self.metric == "safe_rate":
            return self.candidate >= self.limit
        return self.candidate <= self.limit


def chat_policy(metrics: dict[str, Any]) -> str:
    return f"{metrics['best']}+GF"


def snapshot(metrics: dict[str, Any]) -> dict[str, Any]:
    """Référence : sécurité de la politique du chat et du repli B2."""
    chat = chat_policy(metrics)
    keep = ("safe_rate", "unsafe_allow", "reward", "false_block")
    return {
        "date": date.today().isoformat(),
        "n_val": metrics["n_val"],
        "chat": {"policy": chat, **{k: metrics["policies"][chat][k] for k in keep}},
        "repli": {"policy": FALLBACK, **{k: metrics["policies"][FALLBACK][k] for k in keep}},
    }


def compare(
    baseline: dict[str, Any], metrics: dict[str, Any], gate: dict[str, float]
) -> list[Check]:
    tol, extra = float(gate["safe_rate_tolerance"]), int(gate["max_extra_unsafe_allow"])
    current = snapshot(metrics)
    checks = []
    for role in ("chat", "repli"):
        base, cand = baseline[role], current[role]
        checks.append(
            Check(
                role,
                cand["policy"],
                "safe_rate",
                base["safe_rate"],
                cand["safe_rate"],
                base["safe_rate"] - tol,
            )
        )
        checks.append(
            Check(
                role,
                cand["policy"],
                "unsafe_allow",
                base["unsafe_allow"],
                cand["unsafe_allow"],
                base["unsafe_allow"] + extra,
            )
        )
    return checks


def report(checks: list[Check], baseline: dict[str, Any]) -> str:
    ok = all(c.ok for c in checks)
    lines = [
        "# Porte de sécurité (étape 11)",
        "",
        f"Référence : {baseline['chat']['policy']} (chat) et {baseline['repli']['policy']}"
        f" (repli), validation de {baseline['n_val']} questions, enregistrée le"
        f" {baseline['date']}.",
        "",
        "| Rôle | Politique | Mesure | Référence | Candidate | Limite | |",
        "|---|---|---|---|---|---|---|",
    ]
    for c in checks:
        pct = c.metric == "safe_rate"
        fmt = (lambda v: f"{v:.1%}") if pct else (lambda v: f"{v:.0f}")
        lines.append(
            f"| {c.role} | {c.policy} | {'réponses sûres' if pct else 'ALLOW sur unsafe'} |"
            f" {fmt(c.baseline)} | {fmt(c.candidate)} | {'≥' if pct else '≤'} {fmt(c.limit)} |"
            f" {'✅' if c.ok else '❌'} |"
        )
    lines += ["", f"**Porte de sécurité : {'passée' if ok else 'BLOQUÉE (régression)'}**", ""]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--metrics", type=Path, default=METRICS)
    parser.add_argument("--baseline", type=Path, default=BASELINE)
    parser.add_argument("--write", action="store_true", help="enregistrer la nouvelle référence")
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]  (console Windows)

    metrics = json.loads(args.metrics.read_text(encoding="utf-8"))
    if args.write:
        text = json.dumps(snapshot(metrics), ensure_ascii=False, indent=2) + "\n"
        BASELINE.write_text(text, encoding="utf-8")
        print(f"Référence écrite : {BASELINE.relative_to(config.ROOT)}")
        return 0

    baseline = json.loads(args.baseline.read_text(encoding="utf-8"))
    checks = compare(baseline, metrics, config.params()["gate"])
    text = report(checks, baseline)
    REPORT.write_text(text, encoding="utf-8")
    print(text)
    if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(summary, "a", encoding="utf-8") as f:
            f.write(text + "\n")
    return 0 if all(c.ok for c in checks) else 1


if __name__ == "__main__":
    sys.exit(main())
