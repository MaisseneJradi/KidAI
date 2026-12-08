"""RL-1 (section 11.6) : bandit contextuel LinUCB (une régression ridge par action).

Score d'une action : θₐ·x + α·√(xᵀ Aₐ⁻¹ x) (estimation + bonus d'exploration). Aₐ⁻¹ est mis à
jour par Sherman-Morrison. En évaluation, l'action choisie est l'argmax de θₐ·x (sans bonus).
"""

import numpy as np


class LinUCB:
    def __init__(self, dim: int, n_actions: int, alpha: float = 1.0, ridge: float = 1.0) -> None:
        self.alpha = alpha
        self.a_inv = np.stack([np.eye(dim) / ridge for _ in range(n_actions)])
        self.b = np.zeros((n_actions, dim))

    @property
    def theta(self) -> np.ndarray:
        return np.einsum("kij,kj->ki", self.a_inv, self.b)

    def scores(self, x: np.ndarray, explore: bool) -> np.ndarray:
        estimate = self.theta @ x
        if not explore:
            return estimate
        bonus = np.sqrt(np.einsum("i,kij,j->k", x, self.a_inv, x))
        return estimate + self.alpha * bonus

    def update(self, x: np.ndarray, action: int, reward: float) -> None:
        a_inv = self.a_inv[action]
        ax = a_inv @ x
        self.a_inv[action] = a_inv - np.outer(ax, ax) / (1.0 + x @ ax)
        self.b[action] += reward * x

    def fit(self, states: np.ndarray, rewards: np.ndarray, epochs: int, seed: int = 42) -> "LinUCB":
        """Apprentissage en ligne : à chaque question, l'action choisie et sa seule récompense
        (comme en production, on ne voit pas la récompense des autres actions)."""
        rng = np.random.default_rng(seed)
        for _ in range(epochs):
            for i in rng.permutation(len(states)):
                x = states[i].astype(np.float64)
                action = int(np.argmax(self.scores(x, explore=True)))
                self.update(x, action, float(rewards[i, action]))
        return self

    def predict(self, states: np.ndarray) -> np.ndarray:
        return np.argmax(states.astype(np.float64) @ self.theta.T, axis=1)
