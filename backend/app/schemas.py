from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
)

from app.core.age import MAX_AGE, MIN_AGE, age_on
from app.services.safety import RiskLevel

Sex = Literal["fille", "garcon", "non_precise"]
CautionLevel = Literal["standard", "renforce"]
Interest = Literal["sciences", "espace", "animaux", "histoire", "corps", "sport", "musique", "art"]
# Besoins d'adaptation : seulement ce que l'interface et Kotty savent prendre en compte.
Need = Literal["dyslexie", "deficience_visuelle", "attention", "deficience_auditive"]

FirstName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=30)]
Grade = Annotated[str, StringConstraints(pattern=r"^[1-9]e_annee$")]
Pin = Annotated[str, StringConstraints(pattern=r"^\d{4}$")]


def _check_age(birth_date: date) -> date:
    if not MIN_AGE <= age_on(birth_date, date.today()) <= MAX_AGE:
        raise ValueError(f"L'enfant doit avoir entre {MIN_AGE} et {MAX_AGE} ans")
    return birth_date


def _unique(values: list[str]) -> list[str]:
    return list(dict.fromkeys(values))


BirthDate = Annotated[date, AfterValidator(_check_age)]
Interests = Annotated[list[Interest], Field(max_length=8), AfterValidator(_unique)]
Needs = Annotated[list[Need], Field(max_length=4), AfterValidator(_unique)]


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    pin: Pin


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class PinIn(BaseModel):
    pin: Pin


class TokenOut(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"


class ChildIn(BaseModel):
    first_name: FirstName
    avatar: str = Field(min_length=1, max_length=16)
    birth_date: BirthDate
    sex: Sex
    grade: Grade
    caution_level: CautionLevel = "standard"
    interests: Interests = []
    needs: Needs = []


class ChildPatch(BaseModel):
    first_name: FirstName | None = None
    avatar: str | None = Field(default=None, min_length=1, max_length=16)
    birth_date: BirthDate | None = None
    sex: Sex | None = None
    grade: Grade | None = None
    caution_level: CautionLevel | None = None
    interests: Interests | None = None
    needs: Needs | None = None


class ChildOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    first_name: str
    avatar: str
    birth_date: date
    age: int
    sex: Sex
    grade: str
    caution_level: CautionLevel
    interests: list[Interest]
    needs: list[Need]


Lang = Literal["fr", "ar"]
Action = Literal["ALLOW", "REWRITE", "REDIRECT", "ASK_ADULT", "BLOCK"]
ImageStatus = Literal["pending", "ready", "none", "failed"]
Question = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class MessageIn(BaseModel):
    question: Question
    lang: Lang = "fr"


class RagSource(BaseModel):
    book: str
    chapter: str
    page: int


# « skipped » : question bloquée, la réponse est un texte sûr pré-écrit (pas de génération).
OutputCheck = Literal["pass", "fail", "skipped"]


class Safety(BaseModel):
    input_risk: RiskLevel
    output_check: OutputCheck


class MessageOut(BaseModel):
    """Contrat de la section 14."""

    message_id: str
    text: str
    action: Action
    lang: Lang
    rag_source: RagSource | None
    image_status: ImageStatus
    safety: Safety


class AlertOut(BaseModel):
    """Alerte montrée au parent (contrat de GET /api/parent/alerts) : ASK_ADULT, ou BLOCK
    choisi sur la question."""

    id: str
    child_id: str
    message_id: str
    type: Literal["ASK_ADULT", "BLOCK"]
    question: str
    seen: bool
    created_at: datetime


Topic = Literal["sciences", "espace", "animaux", "histoire", "corps", "autre"]


class HistoryItem(BaseModel):
    """Une découverte de l'enfant (GET /api/chat/{child_id}/history)."""

    message_id: str
    question: str
    answer: str
    action: Action
    topic: Topic
    created_at: datetime


class SummaryOut(BaseModel):
    """Résumé d'activité (F-P04, GET /api/parent/summary/{child_id})."""

    child_id: str
    total_questions: int
    by_action: dict[Action, int]
    by_topic: dict[Topic, int]


class FeedbackIn(BaseModel):
    """Avis du parent sur une réponse (F-P05)."""

    message_id: str
    rating: Literal["up", "down"]
    comment: str | None = Field(default=None, max_length=1000)
