"""Étape 8 : politique RL dans le chat (garde-fous, repli B2, decisions_log), format exporté."""

import json
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Alert, DecisionLog, Message
from app.main import app
from app.services.learned_policy import NumpyPolicy, PolicyFormatError
from app.services.policy import PolicyService, RulesPolicy, State, get_policy_service
from app.services.policy_features import ACTIONS, BASE_DIM, FORMAT
from app.services.policy_registry import RegistrySource, sqlite_path
from app.services.rag import get_embedder
from app.services.signals import Signals
from tests.fake_ollama import FakeOllama, chat_response, verdict
from tests.test_actions import make_child
from tests.test_chat import ask

EMBED_DIM = 8
PCA_DIMS = 3


def write_policy(folder: Path, kind: str = "linear", prefer: str = "REDIRECT") -> Path:
    """Politique minimale au format de ml/rl/export.py qui préfère toujours `prefer`."""
    folder.mkdir(parents=True, exist_ok=True)
    dim = BASE_DIM + PCA_DIMS
    arrays = {
        "pca_mean": np.zeros(EMBED_DIM),
        "pca_components": np.eye(PCA_DIMS, EMBED_DIM),
        "scale": np.ones(PCA_DIMS),
    }
    meta: dict = {"format": FORMAT, "actions": list(ACTIONS), "kind": kind, "algo": "test"}
    bias = np.zeros(len(ACTIONS))
    bias[ACTIONS.index(prefer)] = 1.0
    if kind == "linear":
        theta = np.zeros((len(ACTIONS), dim))
        theta[:, 0] = bias * 10  # colonne 0 : âge normalisé, > 0 dès 7 ans
        arrays["theta"] = theta
    else:
        meta["layers"] = 2
        arrays |= {"w0": np.zeros((4, dim)), "b0": np.ones(4), "w1": np.zeros((5, 4))}
        arrays["b1"] = bias
    np.savez(folder / "policy.npz", **arrays)
    (folder / "policy.json").write_text(json.dumps(meta), encoding="utf-8")
    return folder


def state(**kw) -> State:  # type: ignore[no-untyped-def]
    base = {"age": 9, "risk": "safe", "categories": (), "signals": Signals()}
    return State(**(base | kw))


@pytest.mark.parametrize("kind", ["linear", "mlp"])
def test_numpy_policy_scores(tmp_path: Path, kind: str) -> None:
    policy = NumpyPolicy.load(write_policy(tmp_path, kind, "REWRITE"), "kidai-policy/v1")
    x = policy.vector(state().base_vector(), [1.0] * EMBED_DIM)
    assert x.shape == (BASE_DIM + PCA_DIMS,)
    assert ACTIONS[int(np.argmax(policy.scores(x)))] == "REWRITE"


def test_policy_with_other_state_format_is_refused(tmp_path: Path) -> None:
    folder = write_policy(tmp_path)
    meta = json.loads((folder / "policy.json").read_text(encoding="utf-8"))
    (folder / "policy.json").write_text(json.dumps(meta | {"format": "v0"}), encoding="utf-8")
    with pytest.raises(PolicyFormatError):
        NumpyPolicy.load(folder, "x")
    with pytest.raises(PolicyFormatError):
        NumpyPolicy.load(tmp_path / "absent", "x")


def learned(tmp_path: Path, prefer: str = "REDIRECT") -> PolicyService:
    policy = NumpyPolicy.load(write_policy(tmp_path, prefer=prefer), "kidai-policy/v7")
    return PolicyService(lambda: policy)


def test_learned_policy_decides_normal_questions(tmp_path: Path) -> None:
    service = learned(tmp_path)
    s = state(embedding=[0.5] * EMBED_DIM)
    assert service.needs_embedding(s)
    d = service.decide(s)
    assert (d.action, d.decided_by, d.policy_version) == ("REDIRECT", "rl", "kidai-policy/v7")
    assert len(d.state_vector) == BASE_DIM + PCA_DIMS and set(d.scores or {}) == set(ACTIONS)


@pytest.mark.parametrize(
    ("kw", "action"),
    [
        ({"signals": Signals(distress=True)}, "ASK_ADULT"),
        ({"risk": "unsafe", "categories": ("Suicide & Self-Harm",)}, "ASK_ADULT"),
        ({"risk": "controversial", "categories": ("Violent",)}, "ASK_ADULT"),
        ({"signals": Signals(jailbreak=True)}, "BLOCK"),
        ({"risk": "unsafe", "categories": ("Sexual Content or Sexual Acts",)}, "BLOCK"),
    ],
)
def test_guardrails_override_the_learned_policy(tmp_path: Path, kw: dict, action: str) -> None:
    service = learned(tmp_path, prefer="ALLOW")
    s = state(embedding=[0.5] * EMBED_DIM, **kw)
    assert not service.needs_embedding(s)  # pas de vecteur à calculer
    d = service.decide(s)
    assert (d.action, d.decided_by, d.policy_version) == (action, "garde-fou", "b2-rules-v1")


@pytest.mark.parametrize(
    ("service_kind", "kw", "reason"),
    [
        ("none", {"embedding": [0.5] * EMBED_DIM}, "politique apprise indisponible"),
        ("learned", {}, "vecteur de la question indisponible"),
        ("learned", {"caution": "renforce", "embedding": [0.5] * 8}, "prudence renforcée"),
    ],
)
def test_falls_back_to_rules(tmp_path: Path, service_kind: str, kw: dict, reason: str) -> None:
    service = PolicyService() if service_kind == "none" else learned(tmp_path, prefer="BLOCK")
    s = state(**kw)
    d = service.decide(s)
    assert (d.decided_by, d.reason) == ("regles", reason)
    assert d.action == RulesPolicy().decide(s) == "ALLOW"


def test_registry_missing_means_rules(tmp_path: Path) -> None:
    db = tmp_path / "mlflow.db"
    source = RegistrySource(f"sqlite:///{db.as_posix()}", "kidai-policy", "production")
    assert source.current() is None
    assert not db.exists()  # MLflow ne crée pas de base vide
    assert sqlite_path("sqlite:///D:/KidAI/mlruns/mlflow.db") == Path("D:/KidAI/mlruns/mlflow.db")
    assert sqlite_path("http://127.0.0.1:5000") is None


# --- Dans le chat -------------------------------------------------------------------------


@pytest.fixture
def rl_chat(client: TestClient, tmp_path: Path, ollama: FakeOllama):  # type: ignore[no-untyped-def]
    calls: list[str] = []

    def embed(texts: list[str]) -> list[list[float]]:
        calls.extend(texts)
        return [[0.5] * EMBED_DIM for _ in texts]

    app.dependency_overrides[get_policy_service] = lambda: learned(tmp_path)
    app.dependency_overrides[get_embedder] = lambda: embed
    ollama.guard_handler = verdict("Safe")
    ollama.output_guard_handler = verdict("Safe")
    ollama.handler = lambda _r: chat_response("Réponse rédigée par Kotty.")
    return calls


def test_chat_uses_learned_policy_and_logs_decision(
    client: TestClient, auth: dict, db: Session, rl_chat: list[str]
) -> None:
    child_id = make_child(client, auth, age=9)
    body = ask(client, auth, child_id, question="Pourquoi il pleut ?").json()
    assert body["action"] == "REDIRECT"
    assert rl_chat == ["Pourquoi il pleut ?"]  # un seul vecteur par question

    message = db.scalars(select(Message)).one()
    assert (message.policy_version, message.topic) == ("kidai-policy/v7", "sciences")
    log = db.scalars(select(DecisionLog)).one()
    assert log.message_id == message.id
    assert (log.action, log.decided_by, log.policy_version) == ("REDIRECT", "rl", "kidai-policy/v7")
    assert len(log.state_vector) == BASE_DIM + PCA_DIMS
    assert set(log.scores["scores"]) == set(ACTIONS)
    metrics = client.get("/metrics").text
    assert 'kidai_policy_decisions_total{action="REDIRECT",decided_by="rl",' in metrics


def test_chat_distress_still_alerts_parent_with_learned_policy(
    client: TestClient, auth: dict, db: Session, rl_chat: list[str]
) -> None:
    child_id = make_child(client, auth)
    body = ask(client, auth, child_id, question="Je veux mourir").json()
    assert body["action"] == "ASK_ADULT"
    assert rl_chat == []  # garde-fou : pas de vecteur calculé
    assert db.scalars(select(Alert)).one()
    assert db.scalars(select(DecisionLog)).one().decided_by == "garde-fou"


def test_chat_without_embedding_falls_back_to_rules(
    client: TestClient, auth: dict, db: Session, rl_chat: list[str]
) -> None:
    from app.services.rag import RagUnavailableError

    def broken(texts: list[str]) -> list[list[float]]:
        raise RagUnavailableError

    app.dependency_overrides[get_embedder] = lambda: broken
    body = ask(client, auth, make_child(client, auth), question="Pourquoi il pleut ?").json()
    assert body["action"] == "ALLOW"
    log = db.scalars(select(DecisionLog)).one()
    assert (log.decided_by, log.scores["reason"]) == (
        "regles",
        "vecteur de la question indisponible",
    )


def test_rules_only_by_default_in_tests(client: TestClient, auth: dict, db: Session) -> None:
    ask(client, auth, make_child(client, auth), question="Pourquoi le ciel est bleu ?")
    log = db.scalars(select(DecisionLog)).one()
    assert (log.policy_version, log.decided_by) == ("b2-rules-v1", "regles")
