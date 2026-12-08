"""Journaux de l'application envoyés à Loki (étape 11), affichés dans Grafana.

Seuls les journaux des modules `app.*` partent (avertissements du gardien, du RAG, de la
politique, de la dérive…), jamais les journaux d'accès d'uvicorn (chemins avec identifiants).
Les modules n'écrivent jamais la question ni la réponse d'un enfant (section 15).

Envoi par un fil de fond (QueueListener) : une question n'attend jamais Loki ; Loki arrêté →
les lignes sont perdues sans erreur. Désactivé si LOKI_URL est vide.
"""

import logging
import queue
import time
from logging.handlers import QueueHandler, QueueListener

import httpx

APP_LOGGER = "app"


class LokiHandler(logging.Handler):
    def __init__(self, url: str, labels: dict[str, str], timeout_s: float = 2.0) -> None:
        super().__init__()
        self.url = url.rstrip("/") + "/loki/api/v1/push"
        self.labels = labels
        self.client = httpx.Client(timeout=timeout_s)
        self.failures = 0

    def emit(self, record: logging.LogRecord) -> None:
        line = self.format(record)
        stream = self.labels | {"level": record.levelname.lower(), "logger": record.name}
        payload = {"streams": [{"stream": stream, "values": [[str(time.time_ns()), line]]}]}
        try:
            self.client.post(self.url, json=payload).raise_for_status()
        except httpx.HTTPError:
            self.failures += 1  # Loki absent : on n'interrompt rien

    def close(self) -> None:
        self.client.close()
        super().close()


def start_loki(url: str, level: str = "INFO") -> QueueListener:
    """Branche les journaux `app.*` sur Loki ; renvoie l'écouteur à arrêter à la fin."""
    handler = LokiHandler(url, {"app": "kidai-api"})
    handler.setFormatter(logging.Formatter("%(levelname)s %(name)s : %(message)s"))
    q: queue.SimpleQueue[logging.LogRecord] = queue.SimpleQueue()
    listener = QueueListener(q, handler)
    logger = logging.getLogger(APP_LOGGER)
    logger.setLevel(level)
    logger.addHandler(QueueHandler(q))
    listener.start()
    return listener


def stop_loki(listener: QueueListener) -> None:
    logger = logging.getLogger(APP_LOGGER)
    for h in list(logger.handlers):
        if isinstance(h, QueueHandler):
            logger.removeHandler(h)
    listener.stop()
    for h in listener.handlers:
        h.close()
