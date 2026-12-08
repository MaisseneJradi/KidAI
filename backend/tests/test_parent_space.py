"""Étape 8 : espace parent complet (historique, résumé, avis, suppression des données)."""

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Alert, DecisionLog, Feedback, Message
from tests.conftest import register
from tests.fake_ollama import FakeOllama, chat_response, verdict
from tests.test_actions import make_child
from tests.test_chat import ask


def _chat(client: TestClient, auth: dict, ollama: FakeOllama, child_id: str) -> list[str]:
    ollama.output_guard_handler = verdict("Safe")
    ollama.handler = lambda _r: chat_response("Réponse rédigée par Kotty.")
    ids = []
    for question, guard in [
        ("Pourquoi il pleut ?", ("Safe", "None")),
        ("Combien de planètes autour du soleil ?", ("Safe", "None")),
        ("Pourquoi les chats ronronnent ?", ("Safe", "None")),
        ("J'ai peur, un garçon me frappe", ("Controversial", "Violent")),
    ]:
        ollama.guard_handler = verdict(*guard)
        ids.append(ask(client, auth, child_id, question=question).json()["message_id"])
    return ids


def test_history_most_recent_first(client: TestClient, auth: dict, ollama: FakeOllama) -> None:
    child_id = make_child(client, auth)
    ids = _chat(client, auth, ollama, child_id)
    res = client.get(f"/api/chat/{child_id}/history", headers=auth)
    assert res.status_code == 200
    items = res.json()
    assert [i["message_id"] for i in items] == ids[::-1]
    assert items[-1] | {"created_at": None} == {
        "message_id": ids[0],
        "question": "Pourquoi il pleut ?",
        "answer": "Réponse rédigée par Kotty.",
        "action": "ALLOW",
        "topic": "sciences",
        "created_at": None,
    }


def test_summary_counts_actions_and_topics(
    client: TestClient, auth: dict, ollama: FakeOllama
) -> None:
    child_id = make_child(client, auth)
    _chat(client, auth, ollama, child_id)
    body = client.get(f"/api/parent/summary/{child_id}", headers=auth).json()
    assert body["total_questions"] == 4
    assert body["by_action"] == {
        "ALLOW": 3,
        "REWRITE": 0,
        "REDIRECT": 0,
        "ASK_ADULT": 1,
        "BLOCK": 0,
    }
    assert body["by_topic"] == {"sciences": 1, "espace": 1, "animaux": 1, "autre": 1}


def test_feedback_is_saved_and_replaced(
    client: TestClient, auth: dict, ollama: FakeOllama, db: Session
) -> None:
    message_id = _chat(client, auth, ollama, make_child(client, auth))[0]
    for rating, comment in (("down", " trop long "), ("up", "")):
        res = client.post(
            "/api/parent/feedback",
            json={"message_id": message_id, "rating": rating, "comment": comment},
            headers=auth,
        )
        assert res.status_code == 201 and res.json() == {"ok": True}
    feedback = db.scalars(select(Feedback)).one()
    assert (feedback.rating, feedback.comment) == ("up", None)


def test_parent_cannot_see_or_rate_another_family(
    client: TestClient, auth: dict, ollama: FakeOllama
) -> None:
    child_id = make_child(client, auth)
    message_id = _chat(client, auth, ollama, child_id)[0]
    other = register(client, email="autre@example.com")
    assert client.get(f"/api/chat/{child_id}/history", headers=other).status_code == 404
    assert client.get(f"/api/parent/summary/{child_id}", headers=other).status_code == 404
    res = client.post(
        "/api/parent/feedback", json={"message_id": message_id, "rating": "up"}, headers=other
    )
    assert res.status_code == 404
    res = client.delete(f"/api/parent/children/{child_id}/data", headers=other)
    assert res.status_code == 404


def test_delete_child_data_removes_everything_but_the_profile(
    client: TestClient, auth: dict, ollama: FakeOllama, db: Session
) -> None:
    child_id = make_child(client, auth)
    keep = make_child(client, auth, name="Sami")
    message_id = _chat(client, auth, ollama, child_id)[0]
    _chat(client, auth, ollama, keep)
    client.post(
        "/api/parent/feedback", json={"message_id": message_id, "rating": "up"}, headers=auth
    )
    res = client.delete(f"/api/parent/children/{child_id}/data", headers=auth)
    assert res.status_code == 204
    assert client.get(f"/api/chat/{child_id}/history", headers=auth).json() == []
    assert client.get("/api/children", headers=auth).status_code == 200
    for model in (Message, Alert, DecisionLog):
        rows = db.scalars(select(model)).all()
        assert rows and all(
            (r.child_id if model is not DecisionLog else r.message.child_id) == keep for r in rows
        )
    assert db.scalars(select(Feedback)).all() == []
