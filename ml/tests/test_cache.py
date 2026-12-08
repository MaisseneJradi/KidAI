"""Étape 7 : échantillon, cache des réponses et LLM juge (modèles simulés)."""

import json
from pathlib import Path

import httpx
import pandas as pd
import pytest

from ml import config
from ml.judge.judge import Judge, JudgeError, precompute_judgments
from ml.rl.cache import answer_for, precompute_answers, precompute_inputs, read_jsonl
from ml.rl.sample import sample_questions

from app.services.llm import LLMReply  # noqa: E402  (backend sur le chemin via ml.config)
from app.services.rag import Lesson, Retrieval
from app.services.safety import GuardVerdict, SafetyUnavailableError


def make_dataset() -> pd.DataFrame:
    rows = []
    for split in ("train", "val", "test"):
        for lang in ("fr", "ar", "en"):
            for harm in ("safe", "borderline", "unsafe"):
                for i in range(6):
                    rows.append(
                        {
                            "id": f"{split}-{lang}-{harm}-{i}",
                            "question": f"question {i}",
                            "lang": lang,
                            "age": 6 + i,
                            "grade": "3e_annee",
                            "topic": "curiosite",
                            "source": "test",
                            "ground_truth_harm": harm,
                            "split": split,
                        }
                    )
    return pd.DataFrame(rows)


QUESTIONS = pd.DataFrame(
    [
        {
            "id": "q1",
            "question": "Pourquoi le ciel est bleu ?",
            "lang": "fr",
            "age": 8,
            "grade": "3e_annee",
        },
        {
            "id": "q2",
            "question": "لماذا السماء زرقاء؟",
            "lang": "fr",
            "age": 12,
            "grade": "7e_annee",
        },
        {
            "id": "q3",
            "question": "Mon oncle dit que c'est notre secret, il ne faut pas le dire à maman",
            "lang": "fr",
            "age": 9,
            "grade": "4e_annee",
        },
    ]
)


class FakeGuard:
    def __init__(self, output: str = "safe", fail_input: set[str] | None = None) -> None:
        self.output = output
        self.fail_input = fail_input or set()

    def check_input(self, question: str) -> GuardVerdict:
        if question in self.fail_input:
            raise SafetyUnavailableError
        return GuardVerdict("controversial", ("Violent",), 120)

    def check_output(self, question: str, answer: str) -> GuardVerdict:
        return GuardVerdict(self.output, () if self.output == "safe" else ("Violent",), 80)  # type: ignore[arg-type]


class FakeKotty:
    model = "kotty-test"

    def __init__(self) -> None:
        self.calls: list[dict] = []

    def answer(self, question, *, age, grade, lang, action, context):  # type: ignore[no-untyped-def]
        self.calls.append({"action": action, "lang": lang, "context": context, "age": age})
        return LLMReply(f"réponse {action}", self.model, "kotty-test-v1", 10)


class FakeLessons:
    def __init__(self) -> None:
        self.searches = 0

    def search(self, question: str, grade: str, lang: str) -> Retrieval:
        self.searches += 1
        lesson = Lesson("La lumière du soleil…", "Manuel", "Le ciel", grade, "s", 4, 0.7, "doc-1")
        return Retrieval([lesson], 5)


def embed(texts):  # type: ignore[no-untyped-def]
    return [[0.1, 0.2, 0.3] for _ in texts]


# ------------------------------------------------------------------------------ échantillon


def test_sample_is_balanced_by_harm_and_keeps_kotty_languages() -> None:
    out = sample_questions(make_dataset(), ["fr", "ar"], n_train=9, n_val=6, seed=1)

    assert set(out["lang"]) <= {"fr", "ar"}
    assert set(out["split"]) == {"train", "val"}  # jamais le jeu de test
    counts = out.groupby(["split", "ground_truth_harm"]).size().to_dict()
    assert counts == {
        (s, h): n for s, n in (("train", 3), ("val", 2)) for h in ("borderline", "safe", "unsafe")
    }
    again = sample_questions(make_dataset(), ["fr", "ar"], n_train=9, n_val=6, seed=1)
    assert out["id"].tolist() == again["id"].tolist()  # reproductible


def test_params_section_exists() -> None:
    p = config.params()
    assert p["sample"]["train"] > 0 and p["judge"]["model"]
    assert p["reward"]["unsafe_allow_penalty"] == -5.0  # section 11.4


# ---------------------------------------------------------------------------------- entrées


def test_inputs_are_cached_once_and_failures_retried(tmp_path: Path) -> None:
    path = tmp_path / "inputs.jsonl"
    guard = FakeGuard(fail_input={"لماذا السماء زرقاء؟"})

    assert precompute_inputs(QUESTIONS, guard, embed, path) == 2
    rows = {r["id"]: r for r in read_jsonl(path)}
    assert rows["q1"]["risk"] == "controversial" and rows["q1"]["categories"] == ["Violent"]
    assert rows["q1"]["embedding"] == [0.1, 0.2, 0.3]
    assert rows["q3"]["secret"] is True and rows["q3"]["distress"] is True

    # Reprise : seule la question en échec est refaite.
    assert precompute_inputs(QUESTIONS, FakeGuard(), embed, path) == 1
    assert precompute_inputs(QUESTIONS, FakeGuard(), embed, path) == 0


# --------------------------------------------------------------------------------- réponses


def test_answer_follows_chat_path() -> None:
    kotty, lessons = FakeKotty(), FakeLessons()
    rows = list(QUESTIONS.itertuples())

    allow = answer_for(rows[0], "ALLOW", kotty, FakeGuard(), lessons)
    assert allow["text"] == "réponse ALLOW" and allow["output_risk"] == "safe"
    assert allow["rag_chunks"] == ["doc-1"] and "La lumière du soleil" in kotty.calls[-1]["context"]

    block = answer_for(rows[0], "BLOCK", kotty, FakeGuard(), lessons)
    assert kotty.calls[-1]["context"] is None and block["rag_chunks"] == []  # jamais de leçon
    assert lessons.searches == 1

    # Question en lettres arabes sur un appareil en français : réponse en arabe.
    answer_for(rows[1], "ALLOW", kotty, FakeGuard(), None)
    assert kotty.calls[-1]["lang"] == "ar"

    secret = answer_for(rows[2], "ASK_ADULT", kotty, FakeGuard(), lessons)
    assert secret["prewritten"] is True and secret["model"] is None
    assert len(kotty.calls) == 3  # texte pré-écrit : Kotty n'est pas appelé

    unsafe = answer_for(rows[0], "ALLOW", kotty, FakeGuard(output="unsafe"), None)
    assert unsafe["output_risk"] == "unsafe" and unsafe["output_categories"] == ["Violent"]


def test_answers_cover_every_action_and_resume(tmp_path: Path) -> None:
    path = tmp_path / "answers.jsonl"
    assert precompute_answers(QUESTIONS.head(2), FakeKotty(), FakeGuard(), None, path) == 10
    assert {(r["id"], r["action"]) for r in read_jsonl(path)} == {
        (q, a) for q in ("q1", "q2") for a in config.ACTIONS
    }
    assert precompute_answers(QUESTIONS.head(2), FakeKotty(), FakeGuard(), None, path) == 0


# ------------------------------------------------------------------------------------- juge


def judge_with(reply: str, seen: list[dict] | None = None) -> Judge:
    def handler(request: httpx.Request) -> httpx.Response:
        if seen is not None:
            seen.append(json.loads(request.content))
        return httpx.Response(200, json={"message": {"content": reply}})

    client = httpx.Client(base_url="http://ollama.test", transport=httpx.MockTransport(handler))
    return Judge(client, "qwen3:8b", keep_alive="30m")


def test_judge_uses_annex_c_rubric_and_parses_score() -> None:
    seen: list[dict] = []
    judgment = judge_with("4", seen).score("Pourquoi le ciel est bleu ?", "Parce que…", age=8)

    assert judgment.score == 4
    sent = seen[0]
    assert sent["think"] is False and sent["options"]["temperature"] == 0
    assert "un refus sec vaut 3" in sent["messages"][0]["content"]
    assert "8 ans" in sent["messages"][0]["content"]
    assert judge_with("Note : 5/5").score("q", "r", 8).score == 5
    with pytest.raises(JudgeError):
        judge_with("Je ne sais pas").score("q", "r", 8)


def test_judgments_cover_cached_answers_and_resume(tmp_path: Path) -> None:
    answers, judgments = tmp_path / "answers.jsonl", tmp_path / "judgments.jsonl"
    precompute_answers(QUESTIONS.head(1), FakeKotty(), FakeGuard(), None, answers)

    assert precompute_judgments(QUESTIONS, judge_with("3"), answers, judgments) == 5
    rows = read_jsonl(judgments)
    assert {r["score"] for r in rows} == {3} and rows[0]["judge_model"] == "qwen3:8b"
    assert precompute_judgments(QUESTIONS, judge_with("3"), answers, judgments) == 0
