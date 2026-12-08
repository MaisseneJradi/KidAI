"""Détection de dérive simple (étape 11) : les questions des 7 derniers jours ressemblent-elles
à celles des 7 jours d'avant ?

Deux dimensions : le sujet (app/services/topics.py) et le risque Qwen3Guard de la question.
Indice de stabilité de population (PSI) : Σ (cur − ref) · ln(cur / ref) sur les proportions.
Lecture habituelle : < 0,1 stable, 0,1–0,25 à surveiller, > 0,25 dérive. Sous `min_messages`
dans une des deux fenêtres, pas de calcul (trop peu de questions pour conclure).

Les jauges Prometheus sont mises à jour toutes les `drift_interval_s` secondes par un fil de
fond (app/main.py) ; `python -m scripts.drift` affiche le même calcul.
"""

import logging
import math
import threading
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from prometheus_client import Gauge
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import Message

logger = logging.getLogger(__name__)

WINDOW = timedelta(days=7)
DIMENSIONS = {
    "topic": (
        Message.topic,
        ("sciences", "espace", "animaux", "histoire", "corps", "autre"),
    ),
    "input_risk": (Message.input_risk, ("safe", "controversial", "unsafe")),
}
STABLE, WATCH = 0.1, 0.25

PSI = Gauge(
    "kidai_drift_psi", "Dérive sur 7 jours (PSI, NaN si trop peu de questions)", ["dimension"]
)
WINDOW_MESSAGES = Gauge(
    "kidai_drift_window_messages", "Questions par fenêtre de 7 jours", ["window"]
)


@dataclass(frozen=True)
class Drift:
    dimension: str
    psi: float  # nan si trop peu de questions
    reference: dict[str, int]
    current: dict[str, int]

    @property
    def level(self) -> str:
        if math.isnan(self.psi):
            return "insuffisant"
        return "stable" if self.psi < STABLE else "à surveiller" if self.psi < WATCH else "dérive"


def psi(reference: dict[str, int], current: dict[str, int], categories: Iterable[str]) -> float:
    """PSI entre deux comptages ; une petite valeur remplace les proportions nulles."""
    cats = list(categories)
    n_ref, n_cur = sum(reference.values()), sum(current.values())
    if n_ref == 0 or n_cur == 0:
        return math.nan
    eps = 1e-4
    total = 0.0
    for c in cats:
        r = max(reference.get(c, 0) / n_ref, eps)
        k = max(current.get(c, 0) / n_cur, eps)
        total += (k - r) * math.log(k / r)
    return total


def _counts(db: Session, column, start: datetime, end: datetime) -> dict[str, int]:  # type: ignore[no-untyped-def]
    rows = db.execute(
        select(column, func.count())
        .where(Message.created_at >= start, Message.created_at < end)
        .group_by(column)
    ).all()
    return {str(k): int(n) for k, n in rows}


def compute(db: Session, now: datetime | None = None, min_messages: int = 30) -> list[Drift]:
    now = now or datetime.now(UTC)
    out = []
    for name, (column, categories) in DIMENSIONS.items():
        reference = _counts(db, column, now - 2 * WINDOW, now - WINDOW)
        current = _counts(db, column, now - WINDOW, now)
        enough = min(sum(reference.values()), sum(current.values())) >= min_messages
        value = psi(reference, current, categories) if enough else math.nan
        out.append(Drift(name, value, reference, current))
    return out


def publish(results: list[Drift]) -> None:
    for d in results:
        PSI.labels(d.dimension).set(d.psi)
    if results:
        WINDOW_MESSAGES.labels("reference").set(sum(results[0].reference.values()))
        WINDOW_MESSAGES.labels("current").set(sum(results[0].current.values()))


class Monitor:
    """Fil de fond : recalcule et publie la dérive toutes les `interval_s` secondes."""

    def __init__(
        self, session_factory: Callable[[], Session], interval_s: float, min_messages: int
    ) -> None:
        self._factory = session_factory
        self._interval = interval_s
        self._min = min_messages
        self._stop = threading.Event()
        self.runs = 0
        self._thread = threading.Thread(target=self._loop, name="kidai-drift", daemon=True)
        self._thread.start()

    def _loop(self) -> None:
        while not self._stop.is_set():
            try:
                with self._factory() as db:
                    publish(compute(db, min_messages=self._min))
            except Exception as exc:  # base indisponible : on réessaie au tour suivant
                logger.warning("Calcul de dérive impossible : %s", type(exc).__name__)
            self.runs += 1
            self._stop.wait(self._interval)

    def stop(self, timeout: float = 5.0) -> None:
        self._stop.set()
        self._thread.join(timeout)
