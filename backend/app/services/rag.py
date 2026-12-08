"""RAG : leçons des manuels CNP pour ancrer les réponses de Kotty (section 12, étape 6).

L'index Qdrant (data/qdrant, mode local) est construit par `python -m rag.ingest` avec
sentence-transformers. Ici, la question est vectorisée par Ollama avec le même modèle (bge-m3) :
vecteurs identiques (cosinus ≥ 0,9998), sans PyTorch dans le backend.
"""

import logging
import re
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import httpx
from qdrant_client import QdrantClient, models

from app.core.config import settings

logger = logging.getLogger(__name__)

Embedder = Callable[[Sequence[str]], list[list[float]]]

# « الموضوع : أعضاء التنفس » → « أعضاء التنفس » : préfixes de structure des manuels.
_HEADING_PREFIX = re.compile(
    r"^\s*(الموضوع|الدرس|الوحدة|المحور|الحصة|Module|Séance|Chapitre|Leçon)\s*[:：]\s*",
    re.IGNORECASE,
)


class RagUnavailableError(Exception):
    """Index illisible ou vectorisation impossible : Kotty répond alors sans leçon."""


@dataclass(frozen=True)
class Lesson:
    text: str
    book: str
    chapter: str
    grade: str
    subject: str
    page: int
    score: float
    chunk_id: str


@dataclass(frozen=True)
class Retrieval:
    lessons: list[Lesson]
    latency_ms: int


def grade_number(grade: str) -> int:
    """« 5e_annee » → 5 (niveaux du profil enfant comme des manuels)."""
    return int(grade.split("_", 1)[0].rstrip("re"))


def lesson_title(lesson: Lesson) -> str:
    """Titre affichable ; « » si le découpage n'a pas pu le vérifier (rag/chunk.py)."""
    title = _HEADING_PREFIX.sub("", lesson.chapter).strip(" .:-")
    return title if len(title) >= 3 else ""


def citable(lessons: Sequence[Lesson]) -> Lesson | None:
    """Leçon citée à l'enfant : la plus proche. Sans titre vérifié, le frontend cite le manuel
    et la page (toujours exacts) plutôt qu'un titre peut-être hérité d'une autre leçon."""
    return lessons[0] if lessons else None


def format_context(lessons: Sequence[Lesson], max_chars: int) -> str:
    """Leçons pour le prompt, de la plus proche à la moins proche, dans un budget de caractères
    (le modèle 4B a une fenêtre de contexte limitée)."""
    parts: list[str] = []
    used = 0
    for lesson in lessons:
        title = lesson_title(lesson)
        header = f"[{lesson.book}, {lesson.grade.replace('_annee', ' année')}"
        header += f", {title}]" if title else "]"
        sep = 2 if parts else 0  # « \n\n » entre deux leçons
        room = max_chars - used - sep - len(header) - 1
        if room < 200:
            break
        text = lesson.text if len(lesson.text) <= room else lesson.text[:room].rsplit(" ", 1)[0]
        parts.append(f"{header}\n{text}")
        used += sep + len(header) + 1 + len(text)
    return "\n\n".join(parts)


class Retriever:
    def __init__(
        self,
        embed: Embedder,
        qdrant: QdrantClient,
        collection: str,
        top_k: int = 4,
        threshold: float = 0.5,
        filter_lang: bool = False,
    ) -> None:
        self._embed = embed
        self._qdrant = qdrant
        self.collection = collection
        self.top_k = top_k
        self.threshold = threshold
        self.filter_lang = filter_lang

    def search(
        self, question: str, grade: str, lang: str, vector: Sequence[float] | None = None
    ) -> Retrieval:
        """Top-k des fragments de niveau ≤ celui de l'enfant, au-dessus du seuil de similarité.

        Pas de filtre de langue par défaut : en Tunisie les sciences s'enseignent en arabe, et
        bge-m3 relie une question française à la leçon arabe (Kotty répond dans la langue de
        l'enfant). Avec le filtre, une question française ne trouvait que des manuels de français.
        `vector` : vecteur bge-m3 déjà calculé pour la politique RL (pas de second appel).
        """
        must = [models.FieldCondition(key="grade_num", range=models.Range(lte=grade_number(grade)))]
        if self.filter_lang:
            must.append(models.FieldCondition(key="lang", match=models.MatchValue(value=lang)))
        start = time.perf_counter()
        try:
            if vector is None:
                vector = self._embed([question])[0]
            result = self._qdrant.query_points(
                self.collection,
                query=list(vector),
                query_filter=models.Filter(must=must),
                limit=self.top_k,
                score_threshold=self.threshold,
                with_payload=True,
            )
        except RagUnavailableError:
            raise
        except Exception as exc:  # Qdrant local : erreurs variées (fichier, verrou, format)
            # Jamais la question de l'enfant dans les logs (section 15).
            logger.warning("Recherche RAG impossible : %s", type(exc).__name__)
            raise RagUnavailableError from exc
        lessons = [_lesson(p.payload or {}, p.score) for p in result.points]
        return Retrieval(lessons, round((time.perf_counter() - start) * 1000))


def _lesson(payload: dict[str, Any], score: float) -> Lesson:
    return Lesson(
        text=str(payload.get("text", "")),
        book=str(payload.get("book_title", "")),
        chapter=str(payload.get("chapter") or payload.get("unit") or ""),
        grade=str(payload.get("grade", "")),
        subject=str(payload.get("subject", "")),
        page=int(payload.get("page", 0)),
        score=float(score),
        chunk_id=str(payload.get("chunk_id", "")),
    )


def ollama_embedder(
    client: httpx.Client,
    model: str,
    options: dict[str, Any] | None = None,
    keep_alive: str | None = None,
) -> Embedder:
    def embed(texts: Sequence[str]) -> list[list[float]]:
        payload: dict[str, Any] = {"model": model, "input": list(texts)}
        if options:
            payload["options"] = options
        if keep_alive is not None:
            payload["keep_alive"] = keep_alive
        try:
            res = client.post("/api/embed", json=payload)
            res.raise_for_status()
            vectors = res.json()["embeddings"]
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
            logger.warning("Vectorisation Ollama impossible (%s) : %s", model, type(exc).__name__)
            raise RagUnavailableError from exc
        if len(vectors) != len(texts):
            raise RagUnavailableError
        return vectors

    return embed


def open_index(path: Path) -> QdrantClient | None:
    """Index local en lecture ; absent (données LFS non récupérées) → pas de RAG."""
    if not (path / "collection").is_dir():
        logger.warning("Index RAG absent (%s) : Kotty répondra sans leçon", path)
        return None
    try:
        return QdrantClient(path=str(path))
    except Exception as exc:  # verrou déjà pris par un autre processus (ex. rag.search)
        logger.warning("Index RAG inutilisable : %s", type(exc).__name__)
        return None


@lru_cache
def get_embedder() -> Embedder:
    """bge-m3 par Ollama : leçons (RAG) et état de la politique RL (mêmes vecteurs que le cache
    d'entraînement, ml/rl/cache.py)."""
    client = httpx.Client(base_url=settings.ollama_url, timeout=settings.rag_timeout_s)
    # Sur CPU par défaut : sur un GPU de 4 Go, bge-m3 déchargerait Kotty ou le gardien.
    options = None if settings.rag_embed_gpu else {"num_gpu": 0}
    return ollama_embedder(client, settings.rag_embed_model, options, settings.ollama_keep_alive)


@lru_cache
def get_retriever() -> Retriever | None:
    if not settings.rag_enabled:
        return None
    qdrant = open_index(settings.rag_qdrant_path)
    if qdrant is None:
        return None
    return Retriever(
        get_embedder(),
        qdrant,
        settings.rag_collection,
        top_k=settings.rag_top_k,
        threshold=settings.rag_score_threshold,
        filter_lang=settings.rag_filter_lang,
    )
