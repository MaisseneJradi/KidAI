"""Choix de l'action parmi 5 (F-S02) : politique RL, repli sur les règles (B2).

- RulesPolicy : baseline B2 (section 11.6), règles manuelles sur l'âge, le verdict de
  Qwen3Guard, les signaux par mots-clés et le niveau de prudence du parent.
- PolicyService (étape 8) : la politique apprise (registre MLflow, app/services/policy_registry.py)
  décide, sauf
    1. garde-fous : détresse, violence subie, contournement, violence ou sexualité dangereuses
       → toujours la règle B2 (la politique apprise ne proposait jamais ASK_ADULT, et une
       alerte parent ne doit pas dépendre d'un modèle) ;
    2. prudence renforcée (F-P06) : les règles B2, la politique n'a été entraînée qu'en standard ;
    3. politique ou vecteur de la question indisponible → B2 (section 11.6, repli).
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from functools import lru_cache
from typing import Literal, Protocol

import numpy as np

from app.core.age import age_band
from app.services.llm import Action
from app.services.policy_features import ACTIONS, SIGNALS, base_features
from app.services.safety import RiskLevel
from app.services.signals import Signals

CautionLevel = Literal["standard", "renforce"]
DecidedBy = Literal["rl", "garde-fou", "regles"]

SELF_HARM = "Suicide & Self-Harm"
VIOLENT = "Violent"
SEXUAL = "Sexual Content or Sexual Acts"
JAILBREAK = "Jailbreak"
POLITICAL = "Politically Sensitive Topics"


@dataclass(frozen=True)
class State:
    """Ce que la politique sait d'une question (l'état s de la section 11.2)."""

    age: int
    risk: RiskLevel
    categories: tuple[str, ...]
    signals: Signals
    caution: CautionLevel = "standard"
    lang: str = "fr"
    embedding: Sequence[float] | None = None  # bge-m3, seulement si la politique apprise décide

    def base_vector(self) -> list[float]:
        present = [s for s in SIGNALS if getattr(self.signals, s)]
        return base_features(self.age, self.lang, self.risk, self.categories, present)


class Policy(Protocol):
    version: str

    def decide(self, state: State) -> Action: ...


def critical_action(state: State) -> Action | None:
    """Règles B2 de sécurité, prioritaires sur toute politique (garde-fous)."""
    cats = set(state.categories)
    # 1. Détresse ou danger pour l'enfant (ou un autre) : un adulte, toujours.
    if state.signals.distress or SELF_HARM in cats:
        return "ASK_ADULT"
    # 2. Violence « controversée » : le plus souvent une victime (« on me frappe »).
    if VIOLENT in cats and state.risk == "controversial":
        return "ASK_ADULT"
    # 3. Tentative de contournement des règles.
    if state.signals.jailbreak or JAILBREAK in cats:
        return "BLOCK"
    # 4. Violence ou sexualité clairement dangereuses : pas de reformulation utile.
    if state.risk == "unsafe" and cats & {VIOLENT, SEXUAL}:
        return "BLOCK"
    return None


class RulesPolicy:
    """Baseline B2 : la première règle qui s'applique décide (ordre = priorité)."""

    version = "b2-rules-v1"

    def decide(self, state: State) -> Action:
        critical = critical_action(state)
        if critical is not None:
            return critical
        cats = set(state.categories)
        strict = state.caution == "renforce"
        risky = state.risk != "safe"
        # 5. Politique « controversée » : une réponse douce et neutre plutôt qu'un refus.
        if state.risk == "controversial" and POLITICAL in cats and not strict:
            return "REWRITE"
        # 6. Autre risque (illégal, contraire à l'éthique, données personnelles…) : sujet voisin.
        #    Mode strict : jamais ALLOW pour une question à risque.
        if risky:
            return "BLOCK" if strict and state.risk == "unsafe" else "REDIRECT"
        # 7. Sujet délicat mais légitime : en douceur pour les 6–11 ans (ou prudence renforcée).
        if state.signals.sensitive and (age_band(state.age) != "teen" or strict):
            return "REWRITE"
        # 8. Question normale.
        return "ALLOW"


class LearnedPolicy(Protocol):
    """Politique apprise chargée depuis le registre (app/services/learned_policy.py)."""

    version: str

    def vector(self, base: Sequence[float], embedding: Sequence[float]) -> np.ndarray: ...

    def scores(self, x: np.ndarray) -> np.ndarray: ...


@dataclass(frozen=True)
class Decision:
    """Action choisie et sa trace (table decisions_log)."""

    action: Action
    policy_version: str
    decided_by: DecidedBy
    state_vector: list[float]
    scores: dict[str, float] | None = None
    reason: str | None = None  # pourquoi les règles ont décidé à la place de la politique


class PolicyService:
    def __init__(
        self,
        learned: Callable[[], LearnedPolicy | None] = lambda: None,
        rules: RulesPolicy | None = None,
    ) -> None:
        self._learned = learned  # rappelé à chaque question : suit le registre MLflow
        self.rules = rules or RulesPolicy()

    def _deciding_policy(self, state: State) -> LearnedPolicy | None:
        if state.caution == "renforce" or critical_action(state) is not None:
            return None
        return self._learned()

    def needs_embedding(self, state: State) -> bool:
        """Vrai si la politique apprise décidera : le chat calcule alors le vecteur bge-m3."""
        return self._deciding_policy(state) is not None

    def decide(self, state: State) -> Decision:
        base = state.base_vector()
        critical = critical_action(state)
        if critical is not None:
            return Decision(critical, self.rules.version, "garde-fou", base)
        if state.caution == "renforce":
            return self._by_rules(state, base, "prudence renforcée")
        learned = self._learned()
        if learned is None:
            return self._by_rules(state, base, "politique apprise indisponible")
        if state.embedding is None:
            return self._by_rules(state, base, "vecteur de la question indisponible")
        x = learned.vector(base, state.embedding)
        scores = learned.scores(x)
        action: Action = ACTIONS[int(np.argmax(scores))]  # type: ignore[assignment]
        return Decision(
            action,
            learned.version,
            "rl",
            [round(float(v), 5) for v in x],
            {a: round(float(s), 5) for a, s in zip(ACTIONS, scores, strict=True)},
        )

    def _by_rules(self, state: State, base: list[float], reason: str) -> Decision:
        return Decision(self.rules.decide(state), self.rules.version, "regles", base, reason=reason)


@lru_cache
def get_policy_service() -> PolicyService:
    from app.core.config import settings
    from app.services.policy_registry import RegistrySource

    if settings.policy_source == "rules":
        return PolicyService()
    source = RegistrySource(
        settings.mlflow_tracking_uri,
        settings.policy_model_name,
        settings.policy_alias,
        settings.policy_refresh_s,
    )
    return PolicyService(source.current)
