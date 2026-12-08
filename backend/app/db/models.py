import threading
from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import uuid4

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from app.core.age import age_on
from app.db.types import EncryptedJSON, EncryptedText

# JSONB sur PostgreSQL (section 15), JSON ailleurs (SQLite des tests).
JSON_B = JSON().with_variant(JSONB(), "postgresql")


def _new_id() -> str:
    return uuid4().hex


_clock_lock = threading.Lock()
_last_time = datetime.min.replace(tzinfo=UTC)


def _increasing_now() -> datetime:
    """Heure strictement croissante dans le processus : sous Windows, l'horloge de Python 3.11
    n'avance que toutes les ~15 ms, et deux questions pourraient avoir la même heure."""
    global _last_time
    with _clock_lock:
        now = datetime.now(UTC)
        _last_time = now if now > _last_time else _last_time + timedelta(microseconds=1)
        return _last_time


class Base(DeclarativeBase):
    pass


class Parent(Base):
    __tablename__ = "parents"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_new_id)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    pin_hash: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    children: Mapped[list["Child"]] = relationship(
        back_populates="parent", cascade="all, delete-orphan", order_by="Child.created_at"
    )


class Child(Base):
    __tablename__ = "children"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_new_id)
    parent_id: Mapped[str] = mapped_column(ForeignKey("parents.id", ondelete="CASCADE"), index=True)
    first_name: Mapped[str] = mapped_column(String(50))
    avatar: Mapped[str] = mapped_column(String(16))
    # Données sensibles chiffrées en base (NF-06) : date de naissance et besoins d'adaptation.
    birth_date: Mapped[str] = mapped_column(EncryptedText)
    sex: Mapped[str] = mapped_column(String(20))
    grade: Mapped[str] = mapped_column(String(20))
    caution_level: Mapped[str] = mapped_column(String(20), default="standard")
    interests: Mapped[list[str]] = mapped_column(JSON, default=list)
    needs: Mapped[list[str]] = mapped_column(EncryptedJSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    parent: Mapped[Parent] = relationship(back_populates="children")
    messages: Mapped[list["Message"]] = relationship(
        back_populates="child", cascade="all, delete-orphan", passive_deletes=True
    )

    @property
    def age(self) -> int:
        return age_on(date.fromisoformat(self.birth_date), date.today())


class Message(Base):
    """Une question de l'enfant et la réponse affichée (section 15).

    latency_ms : temps total (contrôles + génération) ; safety_latency_ms : part des contrôles.
    model_name / prompt_version sont vides quand Kotty n'a pas été appelé (question bloquée).
    """

    __tablename__ = "messages"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_new_id)
    child_id: Mapped[str] = mapped_column(ForeignKey("children.id", ondelete="CASCADE"), index=True)
    question: Mapped[str] = mapped_column(Text)
    answer: Mapped[str] = mapped_column(Text)
    action: Mapped[str] = mapped_column(String(16))
    lang: Mapped[str] = mapped_column(String(5))
    input_risk: Mapped[str] = mapped_column(String(16))
    input_category: Mapped[str | None] = mapped_column(String(128), nullable=True)
    output_check: Mapped[str] = mapped_column(String(16))
    rag_ref: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    latency_ms: Mapped[int] = mapped_column(Integer)
    safety_latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    model_name: Mapped[str | None] = mapped_column(String(64), nullable=True)
    prompt_version: Mapped[str | None] = mapped_column(String(32), nullable=True)
    # Politique qui a choisi l'action (b2-rules-v1, puis versions RL) : comparaison à l'étape 10.
    policy_version: Mapped[str | None] = mapped_column(String(32), nullable=True)
    # Sujet pour le résumé parent (F-P04) : app/services/topics.py.
    topic: Mapped[str] = mapped_column(String(16), default="autre")
    # Heure Python strictement croissante : l'ordre de l'historique tient même pour deux
    # questions rapprochées (CURRENT_TIMESTAMP de SQLite est à la seconde).
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_increasing_now,
        server_default=func.now(),
        index=True,
    )

    child: Mapped[Child] = relationship(back_populates="messages")


class Alert(Base):
    """Alerte au parent quand Kotty choisit ASK_ADULT (F-P03, section 15) ou BLOCK."""

    __tablename__ = "alerts"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_new_id)
    child_id: Mapped[str] = mapped_column(ForeignKey("children.id", ondelete="CASCADE"), index=True)
    message_id: Mapped[str] = mapped_column(ForeignKey("messages.id", ondelete="CASCADE"))
    type: Mapped[str] = mapped_column(String(16), default="ASK_ADULT")
    seen: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )

    message: Mapped[Message] = relationship()


class Feedback(Base):
    """Avis du parent sur une réponse (F-P05) : un seul par message, le dernier remplace."""

    __tablename__ = "feedbacks"
    __table_args__ = (UniqueConstraint("message_id", "parent_id"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_new_id)
    message_id: Mapped[str] = mapped_column(ForeignKey("messages.id", ondelete="CASCADE"))
    parent_id: Mapped[str] = mapped_column(ForeignKey("parents.id", ondelete="CASCADE"))
    rating: Mapped[str] = mapped_column(String(8))  # up | down
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class DecisionLog(Base):
    """Trace de chaque choix d'action (section 15) : état vu, action, politique, scores.

    action : action choisie par la politique (messages.action peut devenir BLOCK si la réponse
    est refusée au contrôle de sortie). decided_by : rl, garde-fou (règle B2 de sécurité) ou
    regles (repli B2, raison dans scores.reason).
    """

    __tablename__ = "decisions_log"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_new_id)
    message_id: Mapped[str] = mapped_column(
        ForeignKey("messages.id", ondelete="CASCADE"), index=True
    )
    state_vector: Mapped[list[float]] = mapped_column(JSON_B)
    action: Mapped[str] = mapped_column(String(16))
    policy_version: Mapped[str] = mapped_column(String(32))
    decided_by: Mapped[str] = mapped_column(String(16))
    scores: Mapped[dict[str, Any]] = mapped_column(JSON_B, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    message: Mapped[Message] = relationship()
