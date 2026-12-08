"""Export d'une politique apprise au format lu par le backend (app/services/learned_policy.py).

Un dossier `policy.json` + `policy.npz`, numpy seulement : le backend n'a ni PyTorch ni
scikit-learn. LinUCB → modèle linéaire (theta) ; DQN → perceptron (poids du réseau Q).
"""

import json
from pathlib import Path
from typing import Any

import numpy as np

from ml.rl.bandit import LinUCB
from ml.rl.features import FeatureBuilder

from app.services.learned_policy import META, WEIGHTS  # noqa: E402
from app.services.policy_features import ACTIONS, FORMAT  # noqa: E402


def _pca_arrays(features: FeatureBuilder) -> dict[str, np.ndarray]:
    if features.pca is None or features.scale is None:
        raise RuntimeError("FeatureBuilder non entraîné")
    if features.pca.whiten:
        raise ValueError("PCA blanchie non prise en charge par le backend")
    return {
        "pca_mean": features.pca.mean_,
        "pca_components": features.pca.components_,
        "scale": features.scale,
    }


def _dqn_layers(model: Any) -> list[tuple[np.ndarray, np.ndarray]]:
    """Couches linéaires du réseau Q de Stable-Baselines3 (ReLU entre elles)."""
    import torch

    layers = []
    for module in model.policy.q_net.q_net:
        if isinstance(module, torch.nn.Linear):
            layers.append(
                (module.weight.detach().cpu().numpy(), module.bias.detach().cpu().numpy())
            )
        elif not isinstance(module, torch.nn.ReLU):
            raise ValueError(f"couche non prise en charge : {type(module).__name__}")
    return layers


def export_policy(
    model: Any, features: FeatureBuilder, algo: str, folder: Path, info: dict[str, Any]
) -> Path:
    """Écrit la politique dans `folder` ; `info` (métriques, paramètres) va dans policy.json."""
    folder.mkdir(parents=True, exist_ok=True)
    arrays = _pca_arrays(features)
    meta: dict[str, Any] = {"format": FORMAT, "actions": list(ACTIONS), "algo": algo}
    if isinstance(model, LinUCB):
        meta["kind"] = "linear"
        arrays["theta"] = model.theta
    else:
        layers = _dqn_layers(model)
        meta |= {"kind": "mlp", "layers": len(layers)}
        for i, (w, b) in enumerate(layers):
            arrays[f"w{i}"], arrays[f"b{i}"] = w, b
    meta["pca_dims"] = int(arrays["pca_components"].shape[0])
    meta["info"] = info
    np.savez(folder / WEIGHTS, **{k: np.asarray(v, dtype=np.float64) for k, v in arrays.items()})
    (folder / META).write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return folder
