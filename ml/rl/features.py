"""État s d'une question (section 11.2) : partie fixe définie dans le backend
(app/services/policy_features.py, partagée avec le chat), plus le vecteur bge-m3 réduit par PCA.

La PCA n'est apprise que sur les questions d'entraînement ; elle est exportée avec la politique
(ml/rl/export.py) pour que le chat calcule le même vecteur.
"""

import numpy as np
from sklearn.decomposition import PCA

from ml import config  # noqa: F401  (backend sur le chemin)

from app.services.policy_features import (  # noqa: E402
    BANDS,
    BASE_DIM,
    CATEGORIES,
    LANGS,
    RISKS,
    SIGNALS,
)
from app.services.policy_features import base_features as _base  # noqa: E402

__all__ = ["BANDS", "CATEGORIES", "LANGS", "RISKS", "SIGNALS", "FeatureBuilder", "base_features"]


def base_features(age: int, lang: str, inputs: dict) -> list[float]:
    """Partie fixe de l'état à partir d'une ligne du cache (rl_inputs.jsonl)."""
    return _base(
        age, lang, inputs["risk"], inputs["categories"], [s for s in SIGNALS if inputs.get(s)]
    )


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
        return BASE_DIM + (self.pca.n_components_ if self.pca is not None else self.pca_dims)
