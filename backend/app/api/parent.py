from fastapi import APIRouter, HTTPException, Response, status
from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import selectinload

from app.api.deps import CurrentParent, DbSession, owned_child
from app.db.models import Alert, Child, DecisionLog, Feedback, Message
from app.schemas import AlertOut, FeedbackIn, SummaryOut
from app.services.policy_features import ACTIONS
from app.services.topics import Topic

router = APIRouter(prefix="/api/parent", tags=["parent"])


@router.get("/alerts")
def list_alerts(parent: CurrentParent, db: DbSession) -> list[AlertOut]:
    """Alertes (ASK_ADULT, BLOCK) de tous les enfants du parent connecté, les plus récentes
    d'abord."""
    alerts = db.scalars(
        select(Alert)
        .join(Child, Alert.child_id == Child.id)
        .where(Child.parent_id == parent.id)
        .options(selectinload(Alert.message))
        .order_by(Alert.created_at.desc())
    ).all()
    return [
        AlertOut(
            id=a.id,
            child_id=a.child_id,
            message_id=a.message_id,
            type=a.type,  # type: ignore[arg-type]
            question=a.message.question,
            seen=a.seen,
            created_at=a.created_at,
        )
        for a in alerts
    ]


@router.post("/alerts/seen", status_code=status.HTTP_204_NO_CONTENT)
def mark_alerts_seen(parent: CurrentParent, db: DbSession) -> Response:
    """Marque comme vues toutes les alertes du parent (ouverture de l'espace parent) : le badge
    « nouvelles alertes » disparaît. Ajout au contrat de la section 14."""
    children = select(Child.id).where(Child.parent_id == parent.id)
    db.execute(
        update(Alert).where(Alert.child_id.in_(children), Alert.seen.is_(False)).values(seen=True)
    )
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/summary/{child_id}")
def summary(child_id: str, parent: CurrentParent, db: DbSession) -> SummaryOut:
    """Résumé d'activité (F-P04) : nombre de questions, actions et sujets."""
    child = owned_child(db, parent, child_id)

    def count_by(column):  # type: ignore[no-untyped-def]
        rows = db.execute(
            select(column, func.count()).where(Message.child_id == child.id).group_by(column)
        ).all()
        return {key: n for key, n in rows}

    by_action = count_by(Message.action)
    by_topic: dict[Topic, int] = count_by(Message.topic)
    return SummaryOut(
        child_id=child.id,
        total_questions=sum(by_action.values()),
        by_action={a: by_action.get(a, 0) for a in ACTIONS},  # type: ignore[misc]
        by_topic=by_topic,
    )


@router.post("/feedback", status_code=status.HTTP_201_CREATED)
def feedback(payload: FeedbackIn, parent: CurrentParent, db: DbSession) -> dict[str, bool]:
    """Avis 👍 / 👎 sur une réponse d'un de ses enfants (F-P05) ; un nouvel avis remplace."""
    message = db.get(Message, payload.message_id)
    if message is None or db.get(Child, message.child_id).parent_id != parent.id:  # type: ignore[union-attr]
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Réponse introuvable")
    existing = db.scalar(
        select(Feedback).where(Feedback.message_id == message.id, Feedback.parent_id == parent.id)
    )
    item = existing or Feedback(message_id=message.id, parent_id=parent.id)
    item.rating = payload.rating
    item.comment = (payload.comment or "").strip() or None
    db.add(item)
    db.commit()
    return {"ok": True}


@router.delete("/children/{child_id}/data", status_code=status.HTTP_204_NO_CONTENT)
def delete_child_data(child_id: str, parent: CurrentParent, db: DbSession) -> Response:
    """Supprime l'historique de l'enfant (F-P07) : questions, réponses, alertes, avis et
    décisions de la politique. Le profil reste. Explicite plutôt que par ON DELETE CASCADE :
    SQLite (tests) n'applique pas les clés étrangères par défaut."""
    child = owned_child(db, parent, child_id)
    ids = select(Message.id).where(Message.child_id == child.id)
    for model in (Alert, Feedback, DecisionLog):
        db.execute(delete(model).where(model.message_id.in_(ids)))
    db.execute(delete(Message).where(Message.child_id == child.id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
