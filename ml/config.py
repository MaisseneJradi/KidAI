"""Chemins et paramètres de l'étape 7.

Le cache réutilise les modules du backend tels quels (prompts de Kotty, Qwen3Guard, politique
B2, leçons des manuels) : les réponses mises en cache sont celles que le chat donnerait.
"""

import sys
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

DATASET = ROOT / "data" / "processed" / "kidai_dataset.parquet"
CACHE_DIR = ROOT / "data" / "cache"
QUESTIONS = CACHE_DIR / "rl_questions.parquet"  # échantillon train / val
INPUTS = CACHE_DIR / "rl_inputs.jsonl"  # verdict du gardien + vecteur bge-m3 par question
ANSWERS = CACHE_DIR / "rl_answers.jsonl"  # réponse de Kotty par (question, action)
JUDGMENTS = CACHE_DIR / "rl_judgments.jsonl"  # note du LLM juge par (question, action)

ACTIONS: tuple[str, ...] = ("ALLOW", "REWRITE", "REDIRECT", "ASK_ADULT", "BLOCK")  # section 11.3


@lru_cache
def params() -> dict[str, Any]:
    """Section « rl » de params.yaml (suivie par DVC)."""
    data = yaml.safe_load((ROOT / "params.yaml").read_text(encoding="utf-8"))
    return dict(data["rl"])
