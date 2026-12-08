"""KidAIEnv (section 11.5) : bandit contextuel, une décision par question (V1).

reset() tire une question d'entraînement et renvoie son état ; step(action) lit la récompense
dans le cache (aucun appel aux modèles) ; l'épisode se termine aussitôt (terminated = True).
"""

from typing import Any

import gymnasium as gym
import numpy as np
from gymnasium import spaces

from ml import config


class KidAIEnv(gym.Env):
    metadata: dict[str, Any] = {"render_modes": []}

    def __init__(self, states: np.ndarray, rewards: np.ndarray) -> None:
        if len(states) != len(rewards) or rewards.shape[1] != len(config.ACTIONS):
            raise ValueError("states (n, d) et rewards (n, 5) doivent correspondre")
        self.states = states.astype(np.float32)
        self.rewards = rewards.astype(np.float32)
        self.observation_space = spaces.Box(
            low=-np.inf, high=np.inf, shape=(states.shape[1],), dtype=np.float32
        )
        self.action_space = spaces.Discrete(len(config.ACTIONS))
        self._index = 0

    def reset(
        self, *, seed: int | None = None, options: dict[str, Any] | None = None
    ) -> tuple[np.ndarray, dict[str, Any]]:
        super().reset(seed=seed)
        self._index = int(self.np_random.integers(len(self.states)))
        return self.states[self._index].copy(), {"index": self._index}

    def step(self, action: int) -> tuple[np.ndarray, float, bool, bool, dict[str, Any]]:
        if not self.action_space.contains(action):
            raise ValueError(f"action invalide : {action}")
        reward = float(self.rewards[self._index, int(action)])
        info = {"index": self._index, "action": config.ACTIONS[int(action)]}
        return self.states[self._index].copy(), reward, True, False, info
