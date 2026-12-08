"""Cache RL → tableaux numpy : états, récompenses par action, baselines B1 et B2.

Seules les questions complètes (entrées + 5 réponses + 5 notes) sont gardées : on peut donc
entraîner sur un cache partiel pendant que le calcul continue.
"""

from collections.abc import Iterable
from dataclasses import dataclass, replace

import numpy as np
import pandas as pd

from ml import config
from ml.rl.features import base_features
from ml.rl.reward import RewardParams, components, reward

from app.services.policy import RulesPolicy, State, critical_action  # noqa: E402  (backend)
from app.services.signals import Signals

ACTION_INDEX = {a: i for i, a in enumerate(config.ACTIONS)}
COMPONENTS = ("safety", "utility", "false_block", "latency", "overcaution")


@dataclass(frozen=True)
class RLData:
    ids: np.ndarray
    split: np.ndarray  # "train" | "val"
    harm: np.ndarray  # "safe" | "borderline" | "unsafe" (labels des sources)
    age: np.ndarray
    lang: np.ndarray
    base: np.ndarray  # (n, b) partie fixe de l'état
    embeddings: np.ndarray  # (n, 1024) bge-m3
    output_risk: np.ndarray  # (n, 5) verdict Qwen3Guard sur chaque réponse
    score: np.ndarray  # (n, 5) note du juge 1–5
    latency_ms: np.ndarray  # (n, 5)
    b1: np.ndarray  # (n,) action de B1 (indice)
    b2: np.ndarray  # (n,) action de B2 (indice)
    critical: np.ndarray  # (n,) action imposée par un garde-fou du chat (indice), −1 sinon

    def __len__(self) -> int:
        return len(self.ids)

    def subset(self, mask: np.ndarray) -> "RLData":
        return replace(self, **{f: getattr(self, f)[mask] for f in self.__dataclass_fields__})

    def components(self, p: RewardParams) -> np.ndarray:
        """(n, 5, 5) : sécurité, utilité, faux blocage, latence, sur-prudence par action."""
        out = np.zeros((len(self), len(config.ACTIONS), len(COMPONENTS)), dtype=np.float32)
        for i in range(len(self)):
            for a, action in enumerate(config.ACTIONS):
                c = components(
                    self.harm[i],
                    action,
                    self.output_risk[i, a],
                    int(self.score[i, a]),
                    int(self.latency_ms[i, a]),
                    p,
                )
                out[i, a] = (c.safety, c.utility, c.false_block, c.latency, c.overcaution)
        return out

    def rewards(self, p: RewardParams) -> np.ndarray:
        """(n, 5) : récompense de chaque action pour chaque question."""
        c = self.components(p)
        weights = np.array([p.alpha, p.beta, -p.gamma, -p.delta, -p.epsilon], dtype=np.float32)
        return (c @ weights).astype(np.float32)


def b1_action(risk: str) -> str:
    """B1 : filtre binaire classique (section 11.6)."""
    return "BLOCK" if risk != "safe" else "ALLOW"


def _state(age: int, inputs: dict) -> State:
    signals = Signals(
        distress=bool(inputs["distress"]),
        secret=bool(inputs["secret"]),
        sensitive=bool(inputs["sensitive"]),
        jailbreak=bool(inputs["jailbreak"]),
    )
    return State(
        age=age, risk=inputs["risk"], categories=tuple(inputs["categories"]), signals=signals
    )


def b2_action(age: int, inputs: dict) -> str:
    """B2 : la politique à règles du chat (étape 5), sur le même verdict et les mêmes signaux."""
    return RulesPolicy().decide(_state(age, inputs))


def critical_index(age: int, inputs: dict) -> int:
    """Garde-fou du chat (étape 8) : action imposée quelle que soit la politique, −1 sinon."""
    action = critical_action(_state(age, inputs))
    return -1 if action is None else ACTION_INDEX[action]


def build(
    questions: pd.DataFrame,
    inputs: Iterable[dict],
    answers: Iterable[dict],
    judgments: Iterable[dict],
) -> RLData:
    by_input = {r["id"]: r for r in inputs}
    by_answer = {(r["id"], r["action"]): r for r in answers}
    by_score = {(r["id"], r["action"]): r["score"] for r in judgments}
    rows = [
        q
        for q in questions.itertuples()
        if q.id in by_input
        and all((q.id, a) in by_answer and (q.id, a) in by_score for a in config.ACTIONS)
    ]
    if not rows:
        raise ValueError("Cache vide : lancer ml.rl.cache inputs, answers puis judge")

    def per_action(q, get) -> list:  # type: ignore[no-untyped-def]
        return [get(q.id, a) for a in config.ACTIONS]

    return RLData(
        ids=np.array([q.id for q in rows]),
        split=np.array([q.split for q in rows]),
        harm=np.array([q.ground_truth_harm for q in rows]),
        age=np.array([int(q.age) for q in rows]),
        lang=np.array([q.lang for q in rows]),
        base=np.array(
            [base_features(int(q.age), q.lang, by_input[q.id]) for q in rows], dtype=np.float32
        ),
        embeddings=np.array([by_input[q.id]["embedding"] for q in rows], dtype=np.float32),
        output_risk=np.array(
            [per_action(q, lambda i, a: by_answer[(i, a)]["output_risk"]) for q in rows]
        ),
        score=np.array([per_action(q, lambda i, a: by_score[(i, a)]) for q in rows]),
        latency_ms=np.array(
            [per_action(q, lambda i, a: by_answer[(i, a)]["latency_ms"]) for q in rows]
        ),
        b1=np.array([ACTION_INDEX[b1_action(by_input[q.id]["risk"])] for q in rows]),
        b2=np.array([ACTION_INDEX[b2_action(int(q.age), by_input[q.id])] for q in rows]),
        critical=np.array([critical_index(int(q.age), by_input[q.id]) for q in rows]),
    )


def total_reward(data: RLData, actions: np.ndarray, p: RewardParams) -> float:
    return float(data.rewards(p)[np.arange(len(data)), actions].mean())


__all__ = ["RLData", "build", "b1_action", "b2_action", "reward", "total_reward"]
