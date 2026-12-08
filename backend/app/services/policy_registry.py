"""Politique de production lue dans le Model Registry MLflow (étape 8).

Le chat utilise la version désignée par l'alias (« production » par défaut) du modèle
enregistré `kidai-policy`. L'alias est relu toutes les `refresh_s` secondes : déplacer l'alias
dans MLflow (interface web ou `python -m ml.rl.registry promote N`) change la politique du chat
sans redémarrer le backend.

Toute erreur (registre absent, alias supprimé, artefact illisible) → None, et le chat se replie
sur les règles B2. Un avertissement est écrit seulement quand l'état change (pas à chaque
question).
"""

import logging
import tempfile
import threading
import time
from collections.abc import Callable
from pathlib import Path
from urllib.parse import unquote

from app.services.learned_policy import NumpyPolicy, PolicyFormatError

logger = logging.getLogger(__name__)


def sqlite_path(uri: str) -> Path | None:
    """Fichier d'une URI sqlite:///… (None pour un serveur MLflow http)."""
    prefix = "sqlite:///"
    if not uri.startswith(prefix):
        return None
    # sqlite:///D:/x.db (Windows), sqlite:////tmp/x.db (Linux), sqlite:///x.db (relatif).
    return Path(unquote(uri[len(prefix) :]))


class RegistrySource:
    def __init__(
        self,
        tracking_uri: str,
        name: str,
        alias: str,
        refresh_s: float = 30.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.tracking_uri = tracking_uri
        self.name = name
        self.alias = alias
        self.refresh_s = refresh_s
        self._clock = clock
        self._lock = threading.Lock()
        self._checked: float | None = None
        self._policy: NumpyPolicy | None = None
        self._status = ""

    def current(self) -> NumpyPolicy | None:
        with self._lock:
            now = self._clock()
            if self._checked is not None and now - self._checked < self.refresh_s:
                return self._policy
            self._checked = now
            try:
                self._policy = self._resolve()
                self._report(f"politique {self._policy.version}")
            except Exception as exc:  # registre MLflow : erreurs variées (fichier, alias, réseau)
                self._policy = None
                self._report(f"repli sur les règles B2 ({type(exc).__name__}: {exc})", warn=True)
            return self._policy

    def _resolve(self) -> NumpyPolicy:
        db = sqlite_path(self.tracking_uri)
        if db is not None and not db.exists():
            # Ne pas laisser MLflow créer une base vide : aucune politique entraînée ici.
            raise FileNotFoundError(f"registre MLflow absent ({db})")
        import mlflow
        from mlflow import MlflowClient

        client = MlflowClient(tracking_uri=self.tracking_uri, registry_uri=self.tracking_uri)
        mv = client.get_model_version_by_alias(self.name, self.alias)
        version = f"{self.name}/v{mv.version}"
        if self._policy is not None and self._policy.version == version:
            return self._policy
        with tempfile.TemporaryDirectory() as tmp:
            local = mlflow.artifacts.download_artifacts(
                artifact_uri=mv.source, dst_path=tmp, tracking_uri=self.tracking_uri
            )
            policy = NumpyPolicy.load(Path(local), version)
        return policy

    def _report(self, status: str, warn: bool = False) -> None:
        if status == self._status:
            return
        self._status = status
        (logger.warning if warn else logger.info)("Politique de l'enfant : %s", status)


__all__ = ["PolicyFormatError", "RegistrySource", "sqlite_path"]
