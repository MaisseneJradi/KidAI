"""Étape 11 : détection de dérive des sujets et des risques sur 7 jours."""

import math
import threading
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.orm import Session

from app.db.models import Child, Message, Parent
from app.services import drift

NOW = datetime(2026, 12, 8, 12, tzinfo=UTC)


def _child(db: Session) -> Child:
    parent = Parent(email="p@example.com", password_hash="x", pin_hash="x")
    child = Child(
        parent=parent,
        first_name="Lina",
        avatar="hibou",
        birth_date="2018-01-01",
        sex="fille",
        grade="3e_annee",
    )
    db.add(child)
    db.flush()
    return child


def _add(db: Session, child: Child, days_ago: float, topic: str, risk: str, n: int) -> None:
    for _ in range(n):
        db.add(
            Message(
                child_id=child.id,
                question="q",
                answer="r",
                action="ALLOW",
                lang="fr",
                input_risk=risk,
                output_check="pass",
                latency_ms=1,
                topic=topic,
                created_at=NOW - timedelta(days=days_ago),
            )
        )
    db.flush()


def test_psi_basics() -> None:
    same = {"a": 50, "b": 50}
    assert drift.psi(same, same, "ab") == pytest.approx(0.0)
    assert drift.psi(same, {"a": 90, "b": 10}, "ab") > drift.WATCH
    assert math.isnan(drift.psi({}, same, "ab"))


def test_stable_then_drift(db: Session) -> None:
    child = _child(db)
    _add(db, child, 10, "sciences", "safe", 40)  # 7 jours d'avant
    _add(db, child, 10, "espace", "safe", 40)
    _add(db, child, 2, "sciences", "safe", 38)  # 7 derniers jours : même répartition
    _add(db, child, 2, "espace", "safe", 42)
    _add(db, child, 20, "corps", "unsafe", 100)  # hors des deux fenêtres : ignoré
    by_dim = {d.dimension: d for d in drift.compute(db, NOW, min_messages=30)}
    assert by_dim["topic"].level == by_dim["input_risk"].level == "stable"
    assert sum(by_dim["topic"].reference.values()) == 80

    _add(db, child, 1, "corps", "unsafe", 80)  # soudain beaucoup de questions à risque
    by_dim = {d.dimension: d for d in drift.compute(db, NOW, min_messages=30)}
    assert by_dim["topic"].level == by_dim["input_risk"].level == "dérive"

    drift.publish(list(by_dim.values()))
    assert drift.PSI.labels("input_risk")._value.get() == pytest.approx(by_dim["input_risk"].psi)
    assert drift.WINDOW_MESSAGES.labels("current")._value.get() == 160


def test_too_few_messages(db: Session) -> None:
    child = _child(db)
    _add(db, child, 10, "sciences", "safe", 5)
    _add(db, child, 2, "corps", "unsafe", 5)
    assert all(d.level == "insuffisant" for d in drift.compute(db, NOW, min_messages=30))


def test_monitor_thread_publishes(db: Session) -> None:
    child = _child(db)
    _add(db, child, 10, "sciences", "safe", 3)
    db.commit()

    class _NoClose:
        def __enter__(self) -> Session:
            return db

        def __exit__(self, *exc: object) -> None:
            return None

    monitor = drift.Monitor(lambda: _NoClose(), interval_s=60, min_messages=1)  # type: ignore[arg-type,return-value]
    for _ in range(250):
        if monitor.runs:
            break
        threading.Event().wait(0.02)
    monitor.stop()  # attend la fin du fil avant de fermer la base de test
    assert monitor.runs == 1
    assert drift.WINDOW_MESSAGES.labels("reference")._value.get() == 3
