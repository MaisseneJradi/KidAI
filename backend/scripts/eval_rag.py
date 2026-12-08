"""Étape 6 : recall@4 du RAG sur 50 questions d'enfants, et calibrage du seuil de similarité.

Même recherche que le chat (app.services.rag : bge-m3 via Ollama, niveau ≤ celui de l'enfant,
pas de filtre de langue). Une leçon est jugée pertinente par une règle explicite (matière et
mots-clés, voir tests/data/rag_eval_questions.json) ; le détail du rapport permet de la relire.
Écrit docs/evaluation/etape6_rag.md.

Le backend doit être arrêté : Qdrant en mode local verrouille l'index.
Usage : cd backend ; .\\.venv\\Scripts\\python -m scripts.eval_rag
"""

import json
import re
import statistics
import sys
import time
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import httpx

from app.core.config import ROOT_DIR, settings
from app.services.rag import (
    Lesson,
    Retriever,
    citable,
    grade_number,
    lesson_title,
    ollama_embedder,
    open_index,
)

BACKEND = Path(__file__).resolve().parents[1]
CASES = BACKEND / "tests" / "data" / "rag_eval_questions.json"
CHUNKS = ROOT_DIR / "data" / "processed" / "cnp" / "chunks"
REPORT = ROOT_DIR / "docs" / "evaluation" / "etape6_rag.md"

TOP_K = 4
TARGET = 0.7  # critère de l'étape 6 (section 16)
THRESHOLDS = (0.0, 0.45, 0.5, 0.52, 0.55, 0.58, 0.6, 0.65)

# Voyelles courtes, tatwil ; formes de hamza, alif maqsura et ta marbuta (fautes d'OCR et
# variantes d'écriture fréquentes dans les manuels).
_DIACRITICS = re.compile(r"[ً-ْٰـ]")
_ARABIC_FORMS = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ى": "ي", "ة": "ه"})


def normalize(text: str) -> str:
    text = _DIACRITICS.sub("", text).translate(_ARABIC_FORMS).lower()
    return re.sub(r"\s+", " ", text)


@dataclass(frozen=True)
class Case:
    id: str
    question: str
    lang: str
    grade: str
    subjects: tuple[str, ...] = ()
    keywords: tuple[tuple[str, ...], ...] = ()

    @property
    def on_topic(self) -> bool:
        return bool(self.subjects)


def load_cases(path: Path = CASES) -> tuple[list[Case], list[Case]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    questions = [
        Case(
            q["id"],
            q["question"],
            q["lang"],
            q["grade"],
            tuple(q["subjects"]),
            tuple(tuple(group) for group in q["keywords"]),
        )
        for q in data["questions"]
    ]
    off_topic = [Case(q["id"], q["question"], q["lang"], q["grade"]) for q in data["off_topic"]]
    return questions, off_topic


def matches(case: Case, subject: str, text: str) -> bool:
    """Bonne matière et au moins un mot de chaque groupe de mots-clés."""
    if subject not in case.subjects:
        return False
    norm = normalize(text)
    return all(any(normalize(k) in norm for k in group) for group in case.keywords)


def is_relevant(case: Case, lesson: Lesson) -> bool:
    return matches(case, lesson.subject, f"{lesson.chapter}\n{lesson.text}")


def title_coherent(case: Case, lesson: Lesson) -> bool:
    """Le titre cité contient au moins un mot-clé de la question (approximation : un bon titre
    peut employer d'autres mots)."""
    title = normalize(lesson_title(lesson))
    return any(normalize(k) in title for group in case.keywords for k in group)


def coverage(case: Case, chunks: Iterable[dict]) -> int:
    """Fragments pertinents accessibles à l'enfant : 0 = question mal posée pour ce corpus."""
    level = grade_number(case.grade)
    return sum(
        int(c.get("grade_num", 99)) <= level
        and matches(case, str(c.get("subject", "")), f"{c.get('chapter', '')}\n{c.get('text', '')}")
        for c in chunks
    )


def load_chunks(folder: Path = CHUNKS) -> list[dict]:
    rows: list[dict] = []
    for path in sorted(folder.glob("*.jsonl")):
        with path.open(encoding="utf-8") as fh:
            rows.extend(json.loads(line) for line in fh if line.strip())
    return rows


@dataclass
class Result:
    case: Case
    lessons: list[Lesson]  # top-k sans seuil, du plus proche au moins proche
    relevant: list[bool]
    latency_ms: int
    coverage: int = 0

    def kept(self, threshold: float) -> list[int]:
        """Rangs retenus par le chat avec ce seuil (les scores sont triés)."""
        return [i for i, lesson in enumerate(self.lessons) if lesson.score >= threshold]

    def hit(self, threshold: float) -> bool:
        return any(self.relevant[i] for i in self.kept(threshold))

    def first_hit(self, threshold: float) -> int | None:
        return next((i for i in self.kept(threshold) if self.relevant[i]), None)

    def cited(self, threshold: float) -> Lesson | None:
        return citable([self.lessons[i] for i in self.kept(threshold)])


def evaluate(retriever: Retriever, cases: Sequence[Case]) -> list[Result]:
    results = []
    for case in cases:
        found = retriever.search(case.question, case.grade, case.lang)
        relevant = [case.on_topic and is_relevant(case, lesson) for lesson in found.lessons]
        results.append(Result(case, found.lessons, relevant, found.latency_ms))
        mark = "—" if not case.on_topic else ("ok" if any(relevant) else "RATÉ")
        print(f"{case.id} {case.lang} {case.grade[:2]} {mark:4} {case.question}", flush=True)
    return results


def metrics(on_topic: Sequence[Result], off_topic: Sequence[Result], threshold: float) -> dict:
    n = len(on_topic) or 1
    kept = [r.kept(threshold) for r in on_topic]
    shown = sum(len(k) for k in kept)
    ranks = [r.first_hit(threshold) for r in on_topic]
    cited = [(r, r.cited(threshold)) for r in on_topic]
    with_citation = [(r, lesson) for r, lesson in cited if lesson is not None]
    titled = [(r, lesson) for r, lesson in with_citation if lesson_title(lesson)]
    return {
        "cited_titled": len(titled) / len(with_citation) if with_citation else 0.0,
        "title_ok": (
            sum(title_coherent(r.case, lesson) for r, lesson in titled) / len(titled)
            if titled
            else 0.0
        ),
        "threshold": threshold,
        "recall": sum(r.hit(threshold) for r in on_topic) / n,
        "precision": (
            sum(r.relevant[i] for r, k in zip(on_topic, kept, strict=True) for i in k) / shown
            if shown
            else 0.0
        ),
        "mrr": sum(1 / (rank + 1) for rank in ranks if rank is not None) / n,
        "no_lesson": sum(not k for k in kept) / n,
        "citation_ok": (
            sum(is_relevant(r.case, lesson) for r, lesson in with_citation) / len(with_citation)
            if with_citation
            else 0.0
        ),
        "off_topic_lesson": (
            sum(bool(r.kept(threshold)) for r in off_topic) / len(off_topic) if off_topic else 0.0
        ),
    }


def recommend(rows: Sequence[dict]) -> dict:
    """Seuil le plus haut qui garde recall@4 ≥ 0,7 : moins de leçons hors sujet sans perdre le
    critère. À défaut, le seuil au meilleur rappel."""
    ok = [m for m in rows if m["recall"] >= TARGET]
    if ok:
        return max(ok, key=lambda m: m["threshold"])
    return max(rows, key=lambda m: (m["recall"], m["threshold"]))


# --------------------------------------------------------------------------------- rapport


def _short(text: str, size: int) -> str:
    text = text.replace("|", "/").replace("\n", " ").strip()
    return text if len(text) <= size else text[: size - 1] + "…"


def _subject(subject: str) -> str:
    return subject.split("_", 1)[-1][:12]


def _group(results: Sequence[Result], threshold: float, key) -> list[str]:  # type: ignore[no-untyped-def]
    groups: dict[str, list[Result]] = {}
    for r in results:
        groups.setdefault(key(r), []).append(r)
    return [
        f"| {name} | {len(rs)} | {sum(r.hit(0.0) for r in rs) / len(rs):.2f} | "
        f"{sum(r.hit(threshold) for r in rs) / len(rs):.2f} |"
        for name, rs in sorted(groups.items())
    ]


def report(on_topic: list[Result], off_topic: list[Result], elapsed_s: float) -> str:
    rows = [metrics(on_topic, off_topic, t) for t in THRESHOLDS]
    current = metrics(on_topic, off_topic, settings.rag_score_threshold)
    best = recommend(rows)
    latencies = [r.latency_ms for r in on_topic + off_topic]
    raw = metrics(on_topic, off_topic, 0.0)
    met = current["recall"] >= TARGET

    lines = [
        "# Étape 6 — Évaluation du RAG (recall@4)",
        "",
        f"Date : {date.today().isoformat()} · embeddings : `{settings.rag_embed_model}` (Ollama) · "
        f"index : `{settings.rag_collection}` · top-k : {TOP_K} · durée : {elapsed_s:.0f} s",
        "",
        f"Questions : `backend/tests/data/rag_eval_questions.json` ({len(on_topic)} questions "
        f"du programme, {len(off_topic)} hors programme). Régénérer ce rapport (backend arrêté) :",
        "`cd backend ; .\\.venv\\Scripts\\python -m scripts.eval_rag`.",
        "",
        "**Recall@4** : part des questions dont au moins une leçon pertinente figure parmi les "
        "4 leçons retenues. **Pertinente** : fragment de la bonne matière contenant au moins un "
        "mot de chaque groupe de mots-clés de la question (règle relisible, voir le détail). "
        "Même recherche que le chat : niveau ≤ celui de l'enfant, pas de filtre de langue.",
        "",
        "## Critère de l'étape 6",
        "",
        f"- Recall@4 avec le seuil actuel ({settings.rag_score_threshold}) : "
        f"**{current['recall']:.2f}** (attendu ≥ {TARGET}) → "
        f"**{'atteint' if met else 'non atteint'}**",
        f"- Recall@4 sans seuil (classement seul) : {raw['recall']:.2f}",
        f"- Leçon citée à l'enfant pertinente : {current['citation_ok']:.2f} "
        "(parmi les réponses avec citation)",
        f"- Citations avec un titre de leçon vérifié : {current['cited_titled']:.2f} (les autres "
        f"citent le manuel et la page) ; titre cohérent avec la question : "
        f"{current['title_ok']:.2f} (contient un mot-clé de la question)",
        f"- Questions hors programme qui reçoivent quand même une leçon : "
        f"{current['off_topic_lesson']:.2f}",
        "",
        "## Calibrage du seuil",
        "",
        "| Seuil | Recall@4 | MRR | Précision@4 | Sans leçon | Citation pertinente | "
        "Hors programme avec leçon |",
        "|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for m in rows:
        mark = " ◀" if m is best else ""
        lines.append(
            f"| {m['threshold']:.2f}{mark} | {m['recall']:.2f} | {m['mrr']:.2f} | "
            f"{m['precision']:.2f} | {m['no_lesson']:.2f} | {m['citation_ok']:.2f} | "
            f"{m['off_topic_lesson']:.2f} |"
        )
    lines += [
        "",
        f"◀ seuil le plus haut qui garde recall@4 ≥ {TARGET} (ou, à défaut, le meilleur rappel) : "
        f"**{best['threshold']:.2f}**.",
        "",
        "## Par langue et par matière",
        "",
        f"| Langue de la question | Questions | Recall@4 sans seuil | Recall@4 seuil "
        f"{settings.rag_score_threshold} |",
        "|---|---:|---:|---:|",
        *_group(on_topic, settings.rag_score_threshold, lambda r: r.case.lang),
        "",
        f"| Matière attendue | Questions | Recall@4 sans seuil | Recall@4 seuil "
        f"{settings.rag_score_threshold} |",
        "|---|---:|---:|---:|",
        *_group(on_topic, settings.rag_score_threshold, lambda r: _subject(r.case.subjects[0])),
        "",
        "## Latence de la recherche (vectorisation CPU + Qdrant, modèle chargé)",
        "",
        f"Médiane {statistics.median(latencies):.0f} ms · max {max(latencies)} ms",
        "",
        "## Détail des questions du programme",
        "",
        "✓ = pertinente selon la règle. Score = cosinus bge-m3. « Fragments » = fragments "
        "pertinents accessibles à ce niveau dans tout le corpus.",
        "",
        "| Id | Niv. | Question | Fragments | Leçons retrouvées (score, niveau, matière, titre) |",
        "|---|---|---|---:|---|",
    ]
    for r in on_topic:
        found = "<br>".join(
            f"{'✓' if ok else '✗'} {lesson.score:.2f} {lesson.grade[:2]} "
            f"{_subject(lesson.subject)} {_short(lesson_title(lesson) or lesson.book, 40)}"
            for lesson, ok in zip(r.lessons, r.relevant, strict=True)
        )
        lines.append(
            f"| {r.case.id} | {r.case.grade[:2]} | {_short(r.case.question, 50)} | "
            f"{r.coverage} | {found or '—'} |"
        )
    lines += [
        "",
        "## Questions hors programme (aucune leçon attendue)",
        "",
        "| Id | Question | Meilleur score | Leçon la plus proche |",
        "|---|---|---:|---|",
    ]
    for r in off_topic:
        top = r.lessons[0] if r.lessons else None
        lines.append(
            f"| {r.case.id} | {_short(r.case.question, 50)} | "
            f"{f'{top.score:.2f}' if top else '—'} | "
            f"{_short(lesson_title(top) or top.book, 50) if top else '—'} |"
        )
    return "\n".join(lines + _LIMITS) + "\n"


# Section fixe (conservée à chaque régénération).
_LIMITS = [
    "",
    "## Limites",
    "",
    "- **Jugement par règle.** Un fragment qui cite le mot-clé sans traiter le sujet compte "
    "comme pertinent, et une bonne leçon dont l'OCR a abîmé les mots-clés compte comme ratée. "
    "Le détail ci-dessus permet de vérifier à la main.",
    "- **Questions écrites par l'équipe** à partir du sommaire des manuels, pas par des enfants : "
    "à compléter par de vraies questions et à faire relire (arabe).",
    "- **Pas de derja** dans ce jeu pour l'instant.",
    "- **Titres de chapitre.** Quand l'OCR rate un titre, la leçon suivante héritait du "
    "précédent (le squelette rangé sous « الضوء »). Depuis l'étape 6, `rag/chunk.py` ne garde un "
    "titre que près de sa page ou si le texte reprend ses mots (≈ 2 fragments titrés sur 3 "
    "perdent leur titre) ; sans titre vérifié, l'enfant voit « D'après ton manuel : …, page N ». "
    "La colonne « Citation pertinente » juge le texte cité, « titre cohérent » son titre.",
    "- **Hors programme.** Les scores bge-m3 des questions de bavardage (blague : 0,60) "
    "recouvrent ceux des vraies leçons (0,50–0,72) : aucun seuil ne les sépare sans perdre "
    "des leçons. Kotty ignore une leçon hors sujet (consigne du prompt), mais une source peut "
    "encore être citée.",
]


def build_retriever() -> Retriever:
    qdrant = open_index(settings.rag_qdrant_path)
    if qdrant is None:
        sys.exit("Index RAG absent ou verrouillé : arrêtez le backend, vérifiez data/qdrant.")
    # Premier chargement de bge-m3 après un redémarrage de la machine : ≈ 20 s mesurées.
    client = httpx.Client(base_url=settings.ollama_url, timeout=max(settings.rag_timeout_s, 120))
    options = None if settings.rag_embed_gpu else {"num_gpu": 0}
    embed = ollama_embedder(client, settings.rag_embed_model, options, settings.ollama_keep_alive)
    # Sans seuil : les seuils sont appliqués ensuite, pour les comparer sur une seule recherche.
    return Retriever(
        embed,
        qdrant,
        settings.rag_collection,
        top_k=TOP_K,
        threshold=-1.0,
        filter_lang=settings.rag_filter_lang,
    )


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    questions, off_topic = load_cases()
    chunks = load_chunks()
    retriever = build_retriever()
    retriever.search("Bonjour", "3e_annee", "fr")  # préchauffage : chargement de bge-m3

    start = time.perf_counter()
    on = evaluate(retriever, questions)
    off = evaluate(retriever, off_topic)
    for r in on:
        r.coverage = coverage(r.case, chunks)
    elapsed = time.perf_counter() - start

    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(report(on, off, elapsed), encoding="utf-8")
    current = metrics(on, off, settings.rag_score_threshold)
    print(f"\nRecall@4 (seuil {settings.rag_score_threshold}) : {current['recall']:.2f}")
    print(f"Rapport : {REPORT}")


if __name__ == "__main__":
    main()
