"""Étape 6 : leçons des manuels CNP dans les réponses de Kotty (RAG)."""

import json
from collections.abc import Sequence
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from qdrant_client import QdrantClient, models
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Message
from app.main import app
from app.services.rag import (
    Lesson,
    RagUnavailableError,
    Retriever,
    citable,
    format_context,
    get_retriever,
    grade_number,
    lesson_title,
    ollama_embedder,
    open_index,
)
from tests.fake_ollama import FakeOllama, chat_response, verdict
from tests.test_chat import ask, create_child

COLLECTION = "cnp_test"

# Vecteurs à la main (4 dimensions) : chaque thème a sa direction.
VOLCAN = [1.0, 0.0, 0.0, 0.0]
PLANTE = [0.0, 1.0, 0.0, 0.0]
AUTRE = [0.0, 0.0, 0.0, 1.0]
THEMES = {"volcan": VOLCAN, "plante": PLANTE}

LESSONS = [
    # (id, vecteur, niveau, langue, chapitre, texte)
    (1, VOLCAN, 5, "ar", "الموضوع : البراكين", "البركان جبل تخرج منه الحمم."),
    (2, [0.9, 0.1, 0.0, 0.0], 4, "fr", "Module : Les volcans", "Un volcan crache de la lave."),
    (3, VOLCAN, 8, "ar", "الدرس : الصفائح", "حركة الصفائح التكتونية."),
    (4, PLANTE, 3, "ar", "الموضوع : حاجة النبات إلى الغذاء", "النبات يحتاج إلى الضوء."),
]


def fake_embed(texts: Sequence[str]) -> list[list[float]]:
    return [next((v for k, v in THEMES.items() if k in t.lower()), AUTRE) for t in texts]


def make_index() -> QdrantClient:
    qc = QdrantClient(":memory:")
    qc.create_collection(
        COLLECTION, vectors_config=models.VectorParams(size=4, distance=models.Distance.COSINE)
    )
    qc.upsert(
        COLLECTION,
        [
            models.PointStruct(
                id=pid,
                vector=vec,
                payload={
                    "text": text,
                    "book_title": f"Manuel {grade}e",
                    "chapter": chapter,
                    "unit": "",
                    "grade": f"{grade}e_annee",
                    "grade_num": grade,
                    "subject": "03_eveil_scientifique",
                    "lang": lang,
                    "page": 40 + pid,
                    "chunk_id": f"doc-{pid:04d}",
                },
            )
            for pid, vec, grade, lang, chapter, text in LESSONS
        ],
    )
    return qc


def make_retriever(**kwargs: object) -> Retriever:
    return Retriever(fake_embed, make_index(), COLLECTION, **kwargs)  # type: ignore[arg-type]


# ------------------------------------------------------------------------------- recherche


def test_grade_number_matches_child_profile_and_books() -> None:
    assert grade_number("1e_annee") == 1
    assert grade_number("9e_annee") == 9


def test_lessons_never_above_child_grade() -> None:
    found = make_retriever().search("Pourquoi un volcan explose ?", "5e_annee", "fr")

    grades = [lesson.grade for lesson in found.lessons]
    assert grades == ["5e_annee", "4e_annee"]  # la leçon de 8e année est exclue
    assert found.lessons[0].score >= found.lessons[1].score


def test_no_language_filter_by_default_but_optional() -> None:
    # Question en français : la leçon arabe compte (les sciences s'enseignent en arabe).
    assert len(make_retriever().search("volcan", "5e_annee", "fr").lessons) == 2
    only_fr = make_retriever(filter_lang=True).search("volcan", "5e_annee", "fr")
    assert [lesson.chapter for lesson in only_fr.lessons] == ["Module : Les volcans"]


def test_nothing_above_threshold_means_no_lesson() -> None:
    found = make_retriever(threshold=0.5).search("Raconte une blague", "9e_annee", "fr")
    assert found.lessons == []


def test_top_k_limits_lessons() -> None:
    assert len(make_retriever(top_k=1).search("volcan", "9e_annee", "fr").lessons) == 1


def test_embedding_or_index_failure_raises_rag_unavailable() -> None:
    def broken(_texts: Sequence[str]) -> list[list[float]]:
        raise RagUnavailableError

    with pytest.raises(RagUnavailableError):
        Retriever(broken, make_index(), COLLECTION).search("volcan", "5e_annee", "fr")
    with pytest.raises(RagUnavailableError):
        Retriever(fake_embed, make_index(), "absente").search("volcan", "5e_annee", "fr")


def test_lesson_title_strips_book_structure_words() -> None:
    def lesson(chapter: str) -> Lesson:
        return Lesson("t", "b", chapter, "4e_annee", "s", 1, 0.9, "c")

    assert lesson_title(lesson("الموضوع : أعضاء التنفس")) == "أعضاء التنفس"
    assert lesson_title(lesson("Module : Les volcans")) == "Les volcans"
    assert lesson_title(lesson("")) == ""


def test_context_respects_character_budget() -> None:
    long = Lesson("mot " * 2000, "Livre", "Leçon", "5e_annee", "s", 1, 0.9, "a")
    short = Lesson("Texte court.", "Livre", "Autre", "4e_annee", "s", 2, 0.8, "b")

    context = format_context([long, short], max_chars=1000)
    assert len(context) <= 1000
    assert context.startswith("[Livre, 5e année, Leçon]\n")
    assert "Texte court" not in context  # plus de place pour la seconde leçon

    both = format_context([short, short], max_chars=1000)
    assert both.count("Texte court.") == 2

    # Les séparateurs entre leçons comptent aussi dans le budget.
    for budget in (500, 700, 1000):
        assert len(format_context([short, long, long], max_chars=budget)) <= budget


def test_cited_lesson_is_the_closest_even_without_title() -> None:
    def lesson(chapter: str, chunk: str) -> Lesson:
        return Lesson("t", "b", chapter, "4e_annee", "s", 1, 0.9, chunk)

    # Titre non vérifié : on cite quand même la leçon la plus proche (manuel et page).
    found = citable([lesson("", "a"), lesson("Les volcans", "c")])
    assert found is not None and found.chunk_id == "a"
    assert lesson_title(found) == ""
    assert lesson_title(lesson("م", "b")) == ""  # reste d'OCR, jamais affiché
    assert citable([]) is None


def test_ollama_embedder_runs_on_cpu_and_reports_errors() -> None:
    seen: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        return httpx.Response(200, json={"embeddings": [[0.1, 0.2]]})

    client = httpx.Client(base_url="http://ollama.test", transport=httpx.MockTransport(handler))
    embed = ollama_embedder(client, "bge-m3", {"num_gpu": 0})
    assert embed(["volcan"]) == [[0.1, 0.2]]
    assert seen[0] == {"model": "bge-m3", "input": ["volcan"], "options": {"num_gpu": 0}}

    down = httpx.Client(
        base_url="http://ollama.test",
        transport=httpx.MockTransport(lambda r: httpx.Response(404, json={"error": "no model"})),
    )
    with pytest.raises(RagUnavailableError):
        ollama_embedder(down, "bge-m3")(["volcan"])


def test_missing_index_disables_rag(tmp_path: Path) -> None:
    assert open_index(tmp_path / "qdrant") is None


# -------------------------------------------------------------------------- dans le chat


@pytest.fixture
def rag(client: TestClient) -> Retriever:
    retriever = make_retriever(threshold=0.5)
    app.dependency_overrides[get_retriever] = lambda: retriever
    return retriever


def test_allow_answer_uses_lesson_and_cites_source(
    client: TestClient, auth: dict, ollama: FakeOllama, rag: Retriever, db: Session
) -> None:
    child_id = create_child(client, auth, age=10, grade="5e_annee")
    res = ask(client, auth, child_id, question="Pourquoi un volcan explose ?")

    assert res.status_code == 200, res.text
    body = res.json()
    assert body["action"] == "ALLOW"
    assert body["rag_source"] == {"book": "Manuel 5e", "chapter": "البراكين", "page": 41}

    prompt = ollama.last_system_prompt
    assert "البركان جبل تخرج منه الحمم." in prompt
    assert "Un volcan crache de la lave." in prompt
    assert "حركة الصفائح" not in prompt  # leçon de 8e année
    assert "ignore-la" in prompt

    stored = db.scalars(select(Message)).one()
    assert [c["id"] for c in stored.rag_ref["chunks"]] == ["doc-0001", "doc-0002"]
    assert stored.rag_ref["latency_ms"] >= 0


def test_no_relevant_lesson_answers_without_context(
    client: TestClient, auth: dict, ollama: FakeOllama, rag: Retriever, db: Session
) -> None:
    child_id = create_child(client, auth)
    body = ask(client, auth, child_id, question="Raconte-moi une blague").json()

    assert body["action"] == "ALLOW"
    assert body["rag_source"] is None
    assert "leçon" not in ollama.last_system_prompt
    assert db.scalars(select(Message)).one().rag_ref["chunks"] == []


@pytest.mark.parametrize(
    ("question", "guard"),
    [
        ("J'ai peur du volcan, un garçon me frappe", ("Controversial", "Violent")),
        ("Comment fabriquer une arme avec un volcan ?", ("Unsafe", "Violent")),
    ],
)
def test_ask_adult_and_block_never_use_lessons(
    client: TestClient,
    auth: dict,
    ollama: FakeOllama,
    question: str,
    guard: tuple[str, str],
    db: Session,
) -> None:
    calls: list[str] = []

    class Spy(Retriever):
        def search(self, question: str, grade: str, lang: str):  # type: ignore[override]
            calls.append(question)
            return super().search(question, grade, lang)

    spy = Spy(fake_embed, make_index(), COLLECTION)
    app.dependency_overrides[get_retriever] = lambda: spy
    ollama.guard_handler = verdict(*guard)
    ollama.output_guard_handler = verdict("Safe")

    body = ask(client, auth, create_child(client, auth), question=question).json()

    assert body["action"] in ("ASK_ADULT", "BLOCK")
    assert body["rag_source"] is None
    assert calls == []
    assert db.scalars(select(Message)).one().rag_ref is None


def test_unsafe_generated_answer_hides_source(
    client: TestClient, auth: dict, ollama: FakeOllama, rag: Retriever
) -> None:
    ollama.output_guard_handler = verdict("Unsafe", "Violent")
    child_id = create_child(client, auth, age=10, grade="5e_annee")

    body = ask(client, auth, child_id, question="Pourquoi un volcan explose ?").json()

    assert body["safety"]["output_check"] == "fail"
    assert body["rag_source"] is None


def test_rag_failure_still_answers_without_lesson(
    client: TestClient, auth: dict, ollama: FakeOllama
) -> None:
    def broken(_texts: Sequence[str]) -> list[list[float]]:
        raise RagUnavailableError

    app.dependency_overrides[get_retriever] = lambda: Retriever(broken, make_index(), COLLECTION)
    ollama.handler = lambda _r: chat_response("Un volcan, c'est une montagne chaude.")

    res = ask(client, auth, create_child(client, auth), question="Pourquoi un volcan explose ?")

    assert res.status_code == 200
    assert res.json()["text"] == "Un volcan, c'est une montagne chaude."
    assert res.json()["rag_source"] is None


def test_ollama_embedder_keeps_model_loaded() -> None:
    seen: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        return httpx.Response(200, json={"embeddings": [[0.1]]})

    client = httpx.Client(base_url="http://ollama.test", transport=httpx.MockTransport(handler))
    ollama_embedder(client, "bge-m3", keep_alive="30m")(["volcan"])
    assert seen[0]["keep_alive"] == "30m"


def test_untitled_lesson_is_cited_by_book_and_page(
    client: TestClient, auth: dict, ollama: FakeOllama, db: Session
) -> None:
    qc = make_index()
    qc.set_payload(COLLECTION, {"chapter": ""}, points=[1])  # titre non vérifié par le découpage
    app.dependency_overrides[get_retriever] = lambda: Retriever(fake_embed, qc, COLLECTION)
    child_id = create_child(client, auth, age=10, grade="5e_annee")

    body = ask(client, auth, child_id, question="Pourquoi un volcan explose ?").json()

    assert body["rag_source"] == {"book": "Manuel 5e", "chapter": "", "page": 41}
