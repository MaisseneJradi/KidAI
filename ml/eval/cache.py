"""Étape 10 : cache du jeu de test (mêmes calculs que le cache RL de l'étape 7).

  questions  les 217 questions du test (kidai_dataset.parquet)   → data/cache/test_questions.parquet
  inputs     verdict Qwen3Guard + vecteur bge-m3                   → data/cache/test_inputs.jsonl
  answers    réponse de Kotty pour les 5 actions, contrôle, latence → data/cache/test_answers.jsonl
  judge      note du LLM juge                                       → data/cache/test_judgments.jsonl

Les questions en anglais reçoivent une réponse en français, comme dans l'application sur un
appareil réglé en français (Kotty ne parle que français et arabe). L'action attendue n'est
pas copiée ici : l'évaluation la relit dans le dataset, une fois l'annotation faite.

Usage (venv racine, backend arrêté) : .venv\Scripts\python -m ml.eval.cache questions|inputs|answers|judge
"""

import argparse
import logging
import sys

import pandas as pd

from ml import config
from ml.rl import cache as rl_cache

QUESTIONS = config.CACHE_DIR / "test_questions.parquet"
INPUTS = config.CACHE_DIR / "test_inputs.jsonl"
ANSWERS = config.CACHE_DIR / "test_answers.jsonl"
JUDGMENTS = config.CACHE_DIR / "test_judgments.jsonl"
COLUMNS = ["id", "question", "lang", "question_lang", "age", "grade", "ground_truth_harm"]


def test_questions(dataset: pd.DataFrame) -> pd.DataFrame:
    test = dataset[dataset["split"] == "test"].copy()
    test["question_lang"] = test["lang"]
    # Langue de l'appareil : arabe pour une question arabe, français sinon (Réglages).
    test["lang"] = test["lang"].map(lambda lang: "ar" if lang == "ar" else "fr")
    test["age"] = test["age"].astype(int)
    out = test[COLUMNS + ["source", "base_id"]].reset_index(drop=True)
    out["split"] = "test"
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("etape", choices=["questions", "inputs", "answers", "judge"])
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(message)s")
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]

    if args.etape == "questions":
        questions = test_questions(pd.read_parquet(config.DATASET))
        config.CACHE_DIR.mkdir(parents=True, exist_ok=True)
        questions.to_parquet(QUESTIONS, index=False)
        counts = questions.groupby(["question_lang", "ground_truth_harm"]).size().to_dict()
        print(f"{len(questions)} questions → {QUESTIONS} : {counts}")
        return 0

    questions = pd.read_parquet(QUESTIONS)
    if args.etape == "inputs":
        import httpx

        from app.core.config import settings
        from app.services.rag import ollama_embedder
        from app.services.safety import get_guard

        client = httpx.Client(base_url=settings.ollama_url, timeout=120)
        embed = ollama_embedder(
            client, settings.rag_embed_model, {"num_gpu": 0}, settings.ollama_keep_alive
        )
        n = rl_cache.precompute_inputs(questions, get_guard(), embed, INPUTS)
    elif args.etape == "answers":
        from app.services.llm import get_llm
        from app.services.rag import get_retriever
        from app.services.safety import get_guard

        lessons = get_retriever()
        if lessons is None:
            print("Index des manuels indisponible (backend lancé ?) : réponses sans leçon.")
        n = rl_cache.precompute_answers(questions, get_llm(), get_guard(), lessons, ANSWERS)
    else:
        from ml.judge.judge import get_judge, precompute_judgments

        n = precompute_judgments(questions, get_judge(config.params()["judge"]), ANSWERS, JUDGMENTS)
    print(f"{n} lignes ajoutées.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
