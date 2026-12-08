"""Étape 8 : la politique exportée donne dans le backend les mêmes actions qu'à l'entraînement,
et déplacer l'alias du registre MLflow change la politique du chat."""

import numpy as np
import pytest

from ml.rl import registry
from ml.rl.export import export_policy
from ml.rl.features import FeatureBuilder
from ml.rl.train import run
from ml.tests.test_rl import PARAMS, synthetic_cache
from ml.rl.data import build

from app.services.learned_policy import NumpyPolicy, PolicyFormatError  # noqa: E402
from app.services.policy import PolicyService, State  # noqa: E402
from app.services.policy_registry import RegistrySource  # noqa: E402
from app.services.signals import Signals  # noqa: E402


@pytest.fixture(scope="module")
def trained():  # type: ignore[no-untyped-def]
    data = build(*synthetic_cache())
    params = {**PARAMS, "train": {**PARAMS["train"], "dqn": {**PARAMS["train"]["dqn"]}}}
    params["train"]["dqn"]["timesteps"] = 1500
    results = run(data, params)
    features: FeatureBuilder = results.models["features"]
    val = data.subset(data.split == "val")
    return results, features, val


@pytest.mark.parametrize("algo", ["LinUCB", "DQN"])
def test_exported_policy_matches_training(trained, tmp_path, algo) -> None:  # type: ignore[no-untyped-def]
    results, features, val = trained
    model = results.models[algo]
    folder = export_policy(model, features, algo, tmp_path / algo, {"val_reward": 0.0})
    policy = NumpyPolicy.load(folder, f"test/{algo}")

    x_train = features.transform(val.base, val.embeddings)
    x_backend = np.stack([policy.vector(b, e) for b, e in zip(val.base, val.embeddings)])
    assert np.allclose(x_backend, x_train, atol=1e-4)
    expected = (
        model.predict(x_train)
        if algo == "LinUCB"
        else np.asarray(model.predict(x_train, deterministic=True)[0])
    )
    got = np.array([int(np.argmax(policy.scores(x))) for x in x_backend])
    assert (got == expected).mean() >= 0.98  # float32 (entraînement) contre float64


def test_wrong_state_format_is_refused(trained, tmp_path) -> None:  # type: ignore[no-untyped-def]
    results, features, _ = trained
    folder = export_policy(results.models["LinUCB"], features, "LinUCB", tmp_path / "p", {})
    meta = (folder / "policy.json").read_text(encoding="utf-8")
    (folder / "policy.json").write_text(meta.replace("kidai-state-v1", "v0"), encoding="utf-8")
    with pytest.raises(PolicyFormatError):
        NumpyPolicy.load(folder, "x")


def _constant_policy(features: FeatureBuilder, action: int):  # type: ignore[no-untyped-def]
    """LinUCB factice qui préfère toujours `action` (biais sur l'âge normalisé, toujours > 0)."""
    from ml.rl.bandit import LinUCB

    model = LinUCB(features.dim, 5)
    model.b[action, 0] = 10.0
    return model


def test_moving_the_alias_changes_the_chat_policy(trained, tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    import mlflow

    monkeypatch.setenv("MLFLOW_DISABLE_AGENT_HINT", "1")
    _, features, _ = trained
    uri = registry.tracking_uri(tmp_path / "mlruns")
    mlflow.set_tracking_uri(uri)
    mlflow.set_experiment("test")
    client = registry.client(uri)
    versions = {}
    for name, action in (("redirect", 2), ("rewrite", 1)):
        with mlflow.start_run() as run_:
            folder = export_policy(
                _constant_policy(features, action), features, "LinUCB", tmp_path / name, {}
            )
            mlflow.log_artifacts(str(folder), "policy")
        versions[name] = registry.register(client, run_.info.run_id, "policy", {"algo": name})

    now = [0.0]
    source = RegistrySource(uri, registry.MODEL, registry.ALIAS, refresh_s=30, clock=lambda: now[0])
    service = PolicyService(source.current)
    state = State(
        age=9,
        risk="safe",
        categories=(),
        signals=Signals(),
        embedding=[0.1] * features.pca.n_features_in_,
    )
    # Pas encore d'alias : règles B2.
    assert service.decide(state).decided_by == "regles"

    registry.promote(client, versions["redirect"])
    assert any(line.endswith("← production") for line in registry.describe(client))
    now[0] += 31
    first = service.decide(state)
    assert (first.action, first.decided_by) == ("REDIRECT", "rl")
    assert first.policy_version == f"{registry.MODEL}/v{versions['redirect']}"

    # Nouvelle version promue : pas relue avant refresh_s, puis appliquée sans redémarrage.
    registry.promote(client, versions["rewrite"])
    now[0] += 5
    assert service.decide(state).action == "REDIRECT"
    now[0] += 30
    assert service.decide(state).action == "REWRITE"

    # Garde-fou : la détresse va toujours à un adulte, quelle que soit la politique.
    distress = State(**{**state.__dict__, "signals": Signals(distress=True)})
    assert service.decide(distress).decided_by == "garde-fou"
    assert service.decide(distress).action == "ASK_ADULT"

    registry.demote(client)
    now[0] += 31
    assert service.decide(state).decided_by == "regles"
