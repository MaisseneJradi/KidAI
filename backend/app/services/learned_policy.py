"""Politique apprise (étape 7) exécutée dans le backend, sans PyTorch ni scikit-learn.

Format exporté par ml/rl/export.py (un dossier, artefact « policy » du registre MLflow) :
- policy.json : format de l'état, type de modèle, ordre des actions, informations d'entraînement ;
- policy.npz : PCA (pca_mean, pca_components, scale) et poids du modèle :
    linear (LinUCB)  : theta (5 × d), score = theta · x ;
    mlp (DQN)        : w0, b0, w1, b1, … (ReLU entre les couches), score = valeurs Q.
"""

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np

from app.services.policy_features import ACTIONS, BASE_DIM, FORMAT

META = "policy.json"
WEIGHTS = "policy.npz"


class PolicyFormatError(ValueError):
    """Artefact illisible ou entraîné avec un autre format d'état."""


class NumpyPolicy:
    def __init__(self, meta: dict[str, Any], arrays: dict[str, np.ndarray], version: str) -> None:
        if meta.get("format") != FORMAT:
            raise PolicyFormatError(f"format d'état {meta.get('format')!r}, attendu {FORMAT!r}")
        if tuple(meta.get("actions", ())) != ACTIONS:
            raise PolicyFormatError("ordre des actions différent")
        self.meta = meta
        self.version = version
        self.kind = meta["kind"]
        self.mean = arrays["pca_mean"]
        self.components = arrays["pca_components"]
        self.scale = arrays["scale"]
        if self.kind == "linear":
            self.layers = [(arrays["theta"], None)]
        elif self.kind == "mlp":
            n = int(meta["layers"])
            self.layers = [(arrays[f"w{i}"], arrays[f"b{i}"]) for i in range(n)]
        else:
            raise PolicyFormatError(f"type de modèle inconnu : {self.kind!r}")
        dim = BASE_DIM + self.components.shape[0]
        if self.layers[0][0].shape[1] != dim or self.layers[-1][0].shape[0] != len(ACTIONS):
            raise PolicyFormatError("dimensions des poids incohérentes avec l'état")

    @classmethod
    def load(cls, folder: Path, version: str) -> "NumpyPolicy":
        try:
            meta = json.loads((folder / META).read_text(encoding="utf-8"))
            with np.load(folder / WEIGHTS) as npz:
                arrays = {k: npz[k].astype(np.float64) for k in npz.files}
            return cls(meta, arrays, version)
        except PolicyFormatError:
            raise
        except (OSError, ValueError, KeyError) as exc:
            raise PolicyFormatError(f"artefact illisible : {type(exc).__name__}") from exc

    def vector(self, base: Sequence[float], embedding: Sequence[float]) -> np.ndarray:
        """Même calcul que ml.rl.features.FeatureBuilder.transform (PCA sans blanchiment)."""
        reduced = (np.asarray(embedding, dtype=np.float64) - self.mean) @ self.components.T
        return np.concatenate([np.asarray(base, dtype=np.float64), reduced / self.scale])

    def scores(self, x: np.ndarray) -> np.ndarray:
        h = x
        for i, (w, b) in enumerate(self.layers):
            h = w @ h if b is None else w @ h + b
            if i < len(self.layers) - 1:
                h = np.maximum(h, 0.0)
        return h
