"""Étape 11 : journaux app.* envoyés à Loki, sans bloquer ni échouer si Loki est absent."""

import json
import logging
import logging.handlers

import httpx

from app.core import logs


def test_app_logs_are_pushed_to_loki() -> None:
    received: list[dict] = []

    def loki(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/loki/api/v1/push"
        received.append(json.loads(request.content))
        return httpx.Response(204)

    listener = logs.start_loki("http://loki.test:3100")
    handler = listener.handlers[0]
    assert isinstance(handler, logs.LokiHandler)
    handler.client = httpx.Client(transport=httpx.MockTransport(loki))
    logging.getLogger("app.services.rag").warning("Index RAG absent")
    logging.getLogger("uvicorn.access").warning("GET /api/chat/abc/history")  # jamais envoyé
    logs.stop_loki(listener)  # vide la file avant de s'arrêter

    assert len(received) == 1
    stream = received[0]["streams"][0]
    assert stream["stream"] == {
        "app": "kidai-api",
        "level": "warning",
        "logger": "app.services.rag",
    }
    assert stream["values"][0][1] == "WARNING app.services.rag : Index RAG absent"
    assert not any(
        isinstance(h, logging.handlers.QueueHandler) for h in logging.getLogger("app").handlers
    )


def test_loki_down_is_silent() -> None:
    def down(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    handler = logs.LokiHandler("http://loki.test:3100", {"app": "kidai-api"})
    handler.client = httpx.Client(transport=httpx.MockTransport(down))
    handler.emit(logging.LogRecord("app.x", logging.WARNING, __file__, 1, "msg", None, None))
    assert handler.failures == 1
