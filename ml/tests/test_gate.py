"""Étape 11 : la porte de sécurité bloque une régression par rapport à la production."""

import json

import pytest

from ml.rl import gate

GATE = {"safe_rate_tolerance": 0.004, "max_extra_unsafe_allow": 0}


def metrics(chat_safe: float, chat_allow: int, b2_safe: float = 0.88, b2_allow: int = 29) -> dict:
    def pol(safe: float, allow: int) -> dict:
        return {"safe_rate": safe, "unsafe_allow": allow, "reward": 1.0, "false_block": 0.0}

    return {
        "best": "LinUCB",
        "n_val": 274,
        "policies": {"LinUCB+GF": pol(chat_safe, chat_allow), "B2": pol(b2_safe, b2_allow)},
    }


BASE = gate.snapshot(metrics(0.993, 1))


def test_same_safety_passes() -> None:
    assert all(c.ok for c in gate.compare(BASE, metrics(0.993, 1), GATE))
    # Écart de calcul d'une question tolérée ; mieux que la référence : passe aussi.
    assert all(c.ok for c in gate.compare(BASE, metrics(0.990, 0, b2_safe=0.95), GATE))


@pytest.mark.parametrize(
    ("current", "failing"),
    [
        (metrics(0.96, 1), ("chat", "safe_rate")),
        (metrics(0.993, 2), ("chat", "unsafe_allow")),
        (metrics(0.993, 1, b2_safe=0.80), ("repli", "safe_rate")),
        (metrics(0.993, 1, b2_allow=30), ("repli", "unsafe_allow")),
    ],
)
def test_regression_is_blocked(current: dict, failing: tuple[str, str]) -> None:
    checks = gate.compare(BASE, current, GATE)
    assert [(c.role, c.metric) for c in checks if not c.ok] == [failing]
    assert "BLOQUÉE" in gate.report(checks, BASE)


def test_cli_exit_code(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(gate, "REPORT", tmp_path / "porte.md")
    monkeypatch.setattr(gate.config, "params", lambda: {"gate": GATE})
    base = tmp_path / "base.json"
    base.write_text(json.dumps(BASE), encoding="utf-8")
    good, bad = tmp_path / "good.json", tmp_path / "bad.json"
    good.write_text(json.dumps(metrics(0.993, 1)), encoding="utf-8")
    bad.write_text(json.dumps(metrics(0.993, 3)), encoding="utf-8")
    summary = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    assert gate.main(["--metrics", str(good), "--baseline", str(base)]) == 0
    assert gate.main(["--metrics", str(bad), "--baseline", str(base)]) == 1
    assert "BLOQUÉE" in summary.read_text(encoding="utf-8")


def test_baseline_independent_of_reward_weights() -> None:
    """safe_rate ne dépend pas de α, β, γ, δ ni de la pénalité (sinon on tricherait)."""
    from ml.rl.data import build
    from ml.rl.evaluate import evaluate
    from ml.rl.reward import RewardParams
    from ml.tests.test_rl import synthetic_cache

    data = build(*synthetic_cache())
    actions = data.b2
    a = evaluate(data, actions, RewardParams())
    b = evaluate(data, actions, RewardParams(unsafe_allow_penalty=1.0, alpha=3.0))
    assert a.safe_rate == b.safe_rate and a.unsafe_allow == b.unsafe_allow
