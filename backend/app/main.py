from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import auth, chat, children, parent
from app.core import logs, metrics
from app.core.config import settings
from app.db import session
from app.services import drift


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    listener = logs.start_loki(settings.loki_url, settings.log_level) if settings.loki_url else None
    monitor = None
    if settings.drift_interval_s > 0:
        monitor = drift.Monitor(
            session.SessionLocal, settings.drift_interval_s, settings.drift_min_messages
        )
    yield
    if monitor is not None:
        monitor.stop()
    if listener is not None:
        logs.stop_loki(listener)


app = FastAPI(title="KidAI API", version="0.11.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.middleware("http")(metrics.track_requests)

app.include_router(auth.router)
app.include_router(children.router)
app.include_router(chat.router)
app.include_router(parent.router)
# Pour Prometheus, en local. À ne pas exposer publiquement en production.
app.add_api_route(metrics.METRICS_PATH, metrics.metrics, include_in_schema=False)


@app.get("/health")
def health() -> dict[str, str]:
    return {
        "status": "ok",
        "database": "ok" if session.check_database() else "unavailable",
    }
