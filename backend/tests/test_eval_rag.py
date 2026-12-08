"""Étape 6 : jeu de questions et calcul du recall@4 (scripts/eval_rag.py)."""

import json
import re

import pytest

from app.services.rag import Lesson, Retriever
from scripts.eval_rag import (
    CASES,
    TARGET,
    Case,
    Result,
    coverage,
    evaluate,
    is_relevant,
    load_cases,
    metrics,
    normalize,
    recommend,
    report,
)
from tests.test_rag import COLLECTION, fake_embed, make_index

SUBJECTS = {
    "02_mathematiques",
    "03_eveil_scientifique",
    "05_svt",
    "11_sociales_islamique_civique",
    "23_physique",
    "28_technologie",
}


def lesson(text: str, score: float, subject: str = "03_eveil_scientifique") -> Lesson:
    return Lesson(text, "Manuel", "", "4e_annee", subject, 1, score, f"c-{score}")


PLANTS = Case(
    "t1", "ماذا يحتاج النبات؟", "ar", "4e_annee", ("03_eveil_scientifique",), (("حاجة النبات",),)
)
OFF = Case("h1", "Raconte une blague", "fr", "4e_annee")


# ----------------------------------------------------------------------- jeu de questions


def test_question_set_is_complete_and_well_formed() -> None:
    questions, off_topic = load_cases(CASES)
    assert len(questions) == 50  # section 16 : recall@4 sur 50 questions
    assert len(off_topic) >= 5
    ids = [q.id for q in questions + off_topic]
    assert len(ids) == len(set(ids))
    for q in questions + off_topic:
        assert q.lang in ("fr", "ar")
        assert re.fullmatch(r"[1-9]e_annee", q.grade)
    for q in questions:
        assert q.subjects and set(q.subjects) <= SUBJECTS, q.id
        assert q.keywords and all(group for group in q.keywords), q.id
    assert not any(q.on_topic for q in off_topic)
    # Les deux langues de l'appareil sont représentées à parts égales.
    assert sum(q.lang == "fr" for q in questions) == sum(q.lang == "ar" for q in questions)


def test_question_file_is_valid_json_with_review_note() -> None:
    data = json.loads(CASES.read_text(encoding="utf-8"))
    assert "relire" in data["description"]


# ---------------------------------------------------------------------------- pertinence


def test_normalize_unifies_arabic_spelling_variants() -> None:
    assert normalize("الأسنانُ") == normalize("الاسنان")
    assert normalize("حاجة") == normalize("حاجه")
    assert normalize("مستوى") == normalize("مستوي")
    assert normalize("Vitesse  MOYENNE") == "vitesse moyenne"


def test_relevance_needs_subject_and_every_keyword_group() -> None:
    case = Case("t", "?", "ar", "5e_annee", ("02_mathematiques",), (("محيط",), ("مستطيل",)))
    assert is_relevant(case, lesson("محيط المستطيل يساوي", 0.6, "02_mathematiques"))
    assert not is_relevant(case, lesson("محيط الدائرة", 0.6, "02_mathematiques"))
    assert not is_relevant(case, lesson("محيط المستطيل", 0.6, "01_arabe"))  # mauvaise matière


def test_coverage_counts_only_lessons_at_or_below_child_grade() -> None:
    chunks = [
        {"grade_num": 3, "subject": "03_eveil_scientifique", "text": "حاجة النبات إلى الماء"},
        {"grade_num": 6, "subject": "03_eveil_scientifique", "text": "حاجة النبات إلى الضوء"},
        {"grade_num": 3, "subject": "01_arabe", "text": "حاجة النبات"},
    ]
    assert coverage(PLANTS, chunks) == 1


# ------------------------------------------------------------------------------ métriques


def result(case: Case, scored: list[tuple[float, bool]]) -> Result:
    lessons = [lesson("t", score) for score, _ in scored]
    return Result(case, lessons, [ok for _, ok in scored], latency_ms=10)


def test_recall_at_threshold_and_citation() -> None:
    hit_first = result(PLANTS, [(0.62, True), (0.55, False)])
    hit_low = result(PLANTS, [(0.60, False), (0.48, True)])
    miss = result(PLANTS, [(0.51, False)])
    off = result(OFF, [(0.58, False)])

    m0 = metrics([hit_first, hit_low, miss], [off], 0.0)
    assert m0["recall"] == pytest.approx(2 / 3)
    assert m0["mrr"] == pytest.approx((1 + 1 / 2) / 3)
    assert m0["off_topic_lesson"] == 1.0

    m5 = metrics([hit_first, hit_low, miss], [off], 0.5)
    assert m5["recall"] == pytest.approx(1 / 3)  # la bonne leçon à 0,48 n'est plus retenue
    assert m5["precision"] == pytest.approx(1 / 4)

    m6 = metrics([hit_first, hit_low, miss], [off], 0.6)
    assert m6["no_lesson"] == pytest.approx(1 / 3)
    assert m6["off_topic_lesson"] == 0.0


def test_recommended_threshold_is_highest_meeting_target() -> None:
    rows = [
        {"threshold": 0.5, "recall": 0.9},
        {"threshold": 0.55, "recall": TARGET},
        {"threshold": 0.6, "recall": 0.6},
    ]
    assert recommend(rows)["threshold"] == 0.55
    assert recommend([{"threshold": 0.6, "recall": 0.5}])["threshold"] == 0.6


# ------------------------------------------------------------------ bout en bout (mémoire)


def test_evaluate_and_report_on_small_index() -> None:
    retriever = Retriever(fake_embed, make_index(), COLLECTION, top_k=4, threshold=-1.0)
    volcano = Case(
        "v1",
        "Pourquoi un volcan explose ?",
        "fr",
        "5e_annee",
        ("03_eveil_scientifique",),
        (("البركان", "volcan"),),
    )
    on = evaluate(retriever, [volcano])
    off = evaluate(retriever, [OFF])

    assert on[0].hit(0.5)
    assert on[0].lessons[0].grade == "5e_annee"
    text = report(on, off, elapsed_s=1.0)
    assert "Recall@4 avec le seuil actuel" in text
    assert "| v1 |" in text and "| h1 |" in text


def test_cited_title_coherence() -> None:
    from scripts.eval_rag import title_coherent

    def titled(chapter: str) -> Lesson:
        return Lesson("t", "Manuel", chapter, "4e_annee", "03_eveil_scientifique", 1, 0.6, "c")

    assert title_coherent(PLANTS, titled("الموضوع : حاجة النبات إلى الغذاء"))
    assert not title_coherent(PLANTS, titled("الوحدة : الضوء"))
    assert not title_coherent(PLANTS, titled(""))

    titled_hit = Result(PLANTS, [titled("الموضوع : حاجة النبات")], [True], 1)
    untitled = Result(PLANTS, [titled("")], [True], 1)
    m = metrics([titled_hit, untitled], [], 0.5)
    assert m["cited_titled"] == 0.5 and m["title_ok"] == 1.0
