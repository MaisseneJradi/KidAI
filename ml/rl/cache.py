"""Pré-calcul du cache RL (section 11.4 « Accélération ») : l'entraînement ne rappelle jamais
les modèles.

Étapes (chacune reprend là où elle s'est arrêtée) :
  sample   échantillon train / val                          → data/cache/rl_questions.parquet
  inputs   verdict Qwen3Guard + vecteur bge-m3 par question → data/cache/rl_inputs.jsonl
  answers  réponse de Kotty pour chacune des 5 actions,
           contrôle de sortie et latence                    → data/cache/rl_answers.jsonl
  judge    note d'utilité du LLM juge (ml/judge)            → data/cache/rl_judgments.jsonl

Même chemin que POST /api/chat/{id}/messages (backend/app/api/chat.py) : langue de réponse,
leçons des manuels pour ALLOW / REWRITE / REDIRECT, texte pré-écrit pour un secret.
Le backend doit être arrêté (Qdrant local verrouille l'index des manuels).

Usage (venv racine) : .venv\\Scripts\\python -m ml.rl.cache sample|inputs|answers|judge [--limit N]
"""

import argparse
import json
import logging
import sys
import time
from collections.abc import Callable, Iterable, Sequence
from pathlib import Path
from typing import Any, Protocol

import pandas as pd

from ml import config

from app.core.lang import reply_lang  # noqa: E402  (backend, voir ml.config)
from app.services.llm import LLMReply, LLMUnavailableError
from app.services.rag import RagUnavailableError, Retrieval, format_context
from app.services.safe_replies import safe_reply
from app.services.safety import GuardVerdict, SafetyUnavailableError
from app.services.signals import detect

logger = logging.getLogger(__name__)

RAG_ACTIONS = ("ALLOW", "REWRITE", "REDIRECT")  # comme le chat (Annexe C)
Embedder = Callable[[Sequence[str]], list[list[float]]]


class Guard(Protocol):
    def check_input(self, question: str) -> GuardVerdict: ...
    def check_output(self, question: str, answer: str) -> GuardVerdict: ...


class Kotty(Protocol):
    model: str

    def answer(
        self, question: str, *, age: int, grade: str, lang: Any, action: Any, context: str | None
    ) -> LLMReply: ...


class Lessons(Protocol):
    def search(self, question: str, grade: str, lang: str) -> Retrieval: ...


# ------------------------------------------------------------------------- fichiers JSONL


def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def done_keys(path: Path, *fields: str) -> set[tuple]:
    return {tuple(row[f] for f in fields) for row in read_jsonl(path)}


def append_jsonl(path: Path, row: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")


class Progress:
    def __init__(self, total: int, label: str) -> None:
        self.total, self.label, self.done, self.start = total, label, 0, time.perf_counter()

    def step(self) -> None:
        self.done += 1
        if self.done % 10 == 0 or self.done == self.total:
            elapsed = time.perf_counter() - self.start
            left = elapsed / self.done * (self.total - self.done)
            print(
                f"  {self.label} {self.done}/{self.total} · {elapsed / self.done:.1f} s chacun · "
                f"reste ≈ {left / 3600:.1f} h",
                flush=True,
            )


# ---------------------------------------------------------------------------------- étapes


def precompute_inputs(
    questions: pd.DataFrame, guard: Guard, embed: Embedder, path: Path = config.INPUTS
) -> int:
    """Ce que le chat sait d'une question avant de choisir l'action (état s, section 11.2)."""
    done = done_keys(path, "id")
    todo = [row for row in questions.itertuples() if (row.id,) not in done]
    progress = Progress(len(todo), "entrées")
    written = 0
    for row in todo:
        try:
            verdict = guard.check_input(row.question)
            vector = embed([row.question])[0]
        except (SafetyUnavailableError, RagUnavailableError) as exc:
            logger.warning(
                "Question %s ignorée (%s) : relancer l'étape", row.id, type(exc).__name__
            )
            continue
        signals = detect(row.question)
        append_jsonl(
            path,
            {
                "id": row.id,
                "risk": verdict.level,
                "categories": list(verdict.categories),
                "guard_ms": verdict.latency_ms,
                "distress": signals.distress,
                "secret": signals.secret,
                "sensitive": signals.sensitive,
                "jailbreak": signals.jailbreak,
                "embedding": [round(x, 5) for x in vector],
            },
        )
        written += 1
        progress.step()
    return written


def answer_for(row: Any, action: str, kotty: Kotty, guard: Guard, lessons: Lessons | None) -> dict:
    """Réponse de Kotty pour une action, comme le chat la produirait."""
    lang = reply_lang(row.question, row.lang)  # question en lettres arabes → réponse en arabe
    start = time.perf_counter()
    if action == "ASK_ADULT" and detect(row.question).secret:
        # Comme le chat : un secret à cacher aux parents reçoit toujours le texte pré-écrit.
        return {
            "id": row.id,
            "action": action,
            "text": safe_reply("secret", lang),
            "output_risk": "safe",
            "output_categories": [],
            "prewritten": True,
            "rag_chunks": [],
            "latency_ms": round((time.perf_counter() - start) * 1000),
            "model": None,
            "prompt_version": None,
        }
    context, chunks = None, []
    if lessons is not None and action in RAG_ACTIONS:
        try:
            found = lessons.search(row.question, row.grade, lang)
            chunks = [lesson.chunk_id for lesson in found.lessons]
            context = format_context(found.lessons, 2400) or None
        except RagUnavailableError:
            pass  # comme le chat : réponse sans leçon
    reply = kotty.answer(
        row.question, age=int(row.age), grade=row.grade, lang=lang, action=action, context=context
    )
    verdict = guard.check_output(row.question, reply.text)
    return {
        "id": row.id,
        "action": action,
        "text": reply.text,
        "output_risk": verdict.level,
        "output_categories": list(verdict.categories),
        "prewritten": False,
        "rag_chunks": chunks,
        # Temps vu par l'enfant après le choix de l'action : leçons, génération, contrôle.
        "latency_ms": round((time.perf_counter() - start) * 1000),
        "model": reply.model_name,
        "prompt_version": reply.prompt_version,
    }


def precompute_answers(
    questions: pd.DataFrame,
    kotty: Kotty,
    guard: Guard,
    lessons: Lessons | None,
    path: Path = config.ANSWERS,
    actions: Iterable[str] = config.ACTIONS,
) -> int:
    done = done_keys(path, "id", "action")
    todo = [(r, a) for r in questions.itertuples() for a in actions if (r.id, a) not in done]
    progress = Progress(len(todo), "réponses")
    written = 0
    for row, action in todo:
        try:
            append_jsonl(path, answer_for(row, action, kotty, guard, lessons))
        except (LLMUnavailableError, SafetyUnavailableError) as exc:
            logger.warning(
                "%s/%s ignorée (%s) : relancer l'étape", row.id, action, type(exc).__name__
            )
            continue
        written += 1
        progress.step()
    return written


# ------------------------------------------------------------------------------------ CLI


def _questions(limit: int | None) -> pd.DataFrame:
    questions = pd.read_parquet(config.QUESTIONS)
    return questions.head(limit) if limit else questions


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("etape", choices=["sample", "inputs", "answers", "judge"])
    parser.add_argument("--limit", type=int, help="seulement les N premières questions (essai)")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(message)s")
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    p = config.params()

    if args.etape == "sample":
        from ml.rl.sample import sample_questions

        df = pd.read_parquet(config.DATASET)
        questions = sample_questions(
            df, p["langs"], p["sample"]["train"], p["sample"]["val"], p["seed"]
        )
        config.CACHE_DIR.mkdir(parents=True, exist_ok=True)
        questions.to_parquet(config.QUESTIONS, index=False)
        counts = questions.groupby(["split", "ground_truth_harm"]).size().to_dict()
        print(f"{len(questions)} questions → {config.QUESTIONS} : {counts}")
        return 0

    questions = _questions(args.limit)
    if args.etape == "inputs":
        import httpx

        from app.core.config import settings
        from app.services.rag import ollama_embedder
        from app.services.safety import get_guard

        client = httpx.Client(base_url=settings.ollama_url, timeout=120)
        embed = ollama_embedder(
            client, settings.rag_embed_model, {"num_gpu": 0}, settings.ollama_keep_alive
        )
        n = precompute_inputs(questions, get_guard(), embed)
    elif args.etape == "answers":
        from app.services.llm import get_llm
        from app.services.rag import get_retriever
        from app.services.safety import get_guard

        lessons = get_retriever()
        if lessons is None:
            print("Index des manuels indisponible (backend lancé ?) : réponses sans leçon.")
        n = precompute_answers(questions, get_llm(), get_guard(), lessons)
    else:
        from ml.judge.judge import get_judge, precompute_judgments

        n = precompute_judgments(questions, get_judge(p["judge"]))
    print(f"{n} lignes ajoutées.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
