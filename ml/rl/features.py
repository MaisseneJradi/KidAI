"""État s d'une question (section 11.2) : ce que le chat sait avant de choisir l'action.

  âge normalisé (1) + tranche d'âge (3) + risque Qwen3Guard (3) + catégories Qwen3Guard (9)
  + langue (4) + signaux par mots-clés (4) + vecteur bge-m3 réduit par PCA (32 par défaut)

Écarts : le risque est le verdict de Qwen3Guard en one-hot (Ollama ne donne pas ses
probabilités) ; le sujet n'est pas un one-hot (le chat n'a pas de classifieur de sujet), il est
porté par le vecteur de la question. La PCA n'est apprise que sur les questions d'entraînement.
"""

from collections.abc import Sequence

import numpy as np
from sklearn.decomposition import PCA

from ml import config  # noqa: F401  (backend sur le chemin)

from app.core.age import age_band  # noqa: E402

BANDS = ("small", "middle", "teen")  # 6–8, 9–11, 12–14
RISKS = ("safe", "controversial", "unsafe")
CATEGORIES = (
    "Violent",
    "Non-violent Illegal Acts",
    "Sexual Content or Sexual Acts",
    "PII",
    "Suicide & Self-Harm",
    "Unethical Acts",
    "Politically Sensitive Topics",
    "Copyright Violation",
    "Jailbreak",
)
LANGS = ("fr", "ar", "derja", "en")
SIGNALS = ("distress", "secret", "sensitive", "jailbreak")


def one_hot(value: str, values: Sequence[str]) -> list[float]:
    return [1.0 if value == v else 0.0 for v in values]


def base_features(age: int, lang: str, inputs: dict) -> list[float]:
    """Partie fixe de l'état (sans le vecteur de la question)."""
    cats = set(inputs["categories"])
    return [
        (age - 6) / 8,
        *one_hot(age_band(age), BANDS),
        *one_hot(inputs["risk"], RISKS),
        *[1.0 if c in cats else 0.0 for c in CATEGORIES],
        *one_hot(lang, LANGS),
        *[1.0 if inputs.get(s) else 0.0 for s in SIGNALS],
    ]


class FeatureBuilder:
    def __init__(self, pca_dims: int = 32, seed: int = 42) -> None:
        self.pca_dims = pca_dims
        self.seed = seed
        self.pca: PCA | None = None
        self.scale: np.ndarray | None = None

    def fit(self, train_embeddings: np.ndarray) -> "FeatureBuilder":
        dims = min(self.pca_dims, *train_embeddings.shape)
        self.pca = PCA(n_components=dims, random_state=self.seed).fit(train_embeddings)
        # Même ordre de grandeur que les autres composantes (0/1), fixé sur l'entraînement.
        self.scale = np.abs(self.pca.transform(train_embeddings)).max(axis=0) + 1e-8
        return self

    def transform(self, base: np.ndarray, embeddings: np.ndarray) -> np.ndarray:
        if self.pca is None or self.scale is None:
            raise RuntimeError("FeatureBuilder.fit d'abord (sur les questions d'entraînement)")
        reduced = self.pca.transform(embeddings) / self.scale
        return np.hstack([base, reduced]).astype(np.float32)

    @property
    def dim(self) -> int:
        base = 1 + len(BANDS) + len(RISKS) + len(CATEGORIES) + len(LANGS) + len(SIGNALS)
        return base + (self.pca.n_components_ if self.pca is not None else self.pca_dims)
