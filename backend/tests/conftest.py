import os

from cryptography.fernet import Fernet

# Secrets de test, définis avant l'import de l'application.
os.environ["JWT_SECRET"] = "test-secret-" + "x" * 40
os.environ["DATA_ENCRYPTION_KEY"] = Fernet.generate_key().decode()
# Pas de fil de dérive sur la vraie base pendant les tests (tests/test_drift.py le teste).
os.environ["DRIFT_INTERVAL_S"] = "0"

from collections.abc import Iterator  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import Session, sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.db.models import Base  # noqa: E402
from app.db.session import get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.services.llm import get_llm  # noqa: E402
from app.services.policy import PolicyService, get_policy_service  # noqa: E402
from app.services.rag import RagUnavailableError, get_embedder, get_retriever  # noqa: E402
from app.services.safety import get_guard  # noqa: E402
from tests.fake_ollama import FakeOllama  # noqa: E402


@pytest.fixture
def db() -> Iterator[Session]:
    # SQLite en mémoire : rapide et isolé, les modèles n'utilisent que des types portables.
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine, expire_on_commit=False)() as session:
        yield session
    engine.dispose()


@pytest.fixture
def ollama() -> FakeOllama:
    return FakeOllama()


def _no_embedding(texts: list[str]) -> list[list[float]]:
    raise RagUnavailableError


@pytest.fixture
def client(db: Session, ollama: FakeOllama) -> Iterator[TestClient]:
    app.dependency_overrides[get_db] = lambda: db
    # Jamais de vrai Ollama dans les tests.
    app.dependency_overrides[get_llm] = ollama.llm
    app.dependency_overrides[get_guard] = ollama.guard
    # Jamais le vrai index des manuels : les tests du RAG fournissent le leur (tests/test_rag.py).
    app.dependency_overrides[get_retriever] = lambda: None
    # Jamais le vrai registre MLflow ni bge-m3 : règles B2 seules ; tests/test_policy_rl.py
    # fournit ses politiques.
    app.dependency_overrides[get_policy_service] = lambda: PolicyService()
    app.dependency_overrides[get_embedder] = lambda: _no_embedding
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def register(client: TestClient, email: str = "parent@example.com", pin: str = "1234") -> dict:
    res = client.post(
        "/api/auth/parent/register",
        json={"email": email, "password": "motdepasse123", "pin": pin},
    )
    assert res.status_code == 201, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


@pytest.fixture
def auth(client: TestClient) -> dict:
    return register(client)
