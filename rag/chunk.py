"""Découpage du texte des manuels en fragments indexables (cahier des charges, section 12).

Deux niveaux de titres sont reconnus :
  - l'unité  : « الوحدة », « المحور », « المجال », « Module », « Unit »... ;
  - la leçon : « الموضوع », « الدرس », « الحصة », « Leçon », « Séance », « Lesson »...
Un fragment ne mélange jamais deux leçons (ni deux unités) ; chaque section est ensuite
découpée en fenêtres de ≈ CHUNK_TOKENS tokens avec un chevauchement de CHUNK_OVERLAP tokens.
Les en-têtes de page répétés (« الوحدة 2 : جسم الإنسان 35 ») ne créent pas de nouvelle section.
Chaque fragment garde ses métadonnées : grade, subject, lang, book_title, unit, chapter, page.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from dataclasses import asdict, dataclass

from rag import config
from rag.extract import Document
from rag.text_quality import clean

_SEP = r"(?:\s*[:：\-–]|\s+\d|\s*$)"
UNIT_HEADING = re.compile(
    rf"^\s*(?:(?:الوحدة|المحور|المجال|الكفاية){_SEP}|(?:Module|Unit|Domaine)\b)", re.IGNORECASE
)
LESSON_HEADING = re.compile(
    rf"^\s*(?:(?:الموضوع|الدرس|الحصة){_SEP}"
    r"|(?:Le[çc]on|S[ée]quence|S[ée]ance|Chapitre|Lesson|Chapter)\b)",
    re.IGNORECASE,
)
MAX_HEADING_CHARS = 90

# Vérification des titres (étape 6). Quand l'OCR rate un titre, la leçon suivante héritait du
# précédent : le squelette rangé sous « الوحدة : الضوء », et ce titre était cité à l'enfant.
# Un titre est gardé près de sa page (suite normale de la leçon) ; plus loin, seulement si le
# texte du fragment reprend au moins la moitié de ses mots importants.
TITLE_NEAR_PAGES = 2
TITLE_MIN_SHARE = 0.5
_DIACRITICS = re.compile(r"[ً-ْٰـ]")
_ARABIC_FORMS = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ى": "ي", "ة": "ه"})
_TITLE_KEYWORD = re.compile(
    r"^\s*(?:الموضوع|الدرس|الوحده|المحور|الحصه|المجال|الكفايه|module|unit|domaine|le[çc]on|"
    r"s[ée]quence|s[ée]ance|chapitre|lesson|chapter)\b\s*[:：\-–]?\s*\d*\s*[:：\-–]?\s*",
    re.IGNORECASE,
)
_STOPWORDS = frozenset(
    "في من على الي عن مع او ثم بعض كل التي الذي هذه هذا ذلك عند لدي بين حول حسب "
    "dans des les une pour sur avec par aux the and".split()
)
# Mots qui ne disent rien du sujet : structure des manuels, pédagogie, unités des tableaux.
_GENERIC = frozenset(
    "درس دروس حصه حصص وحده محور موضوع هدف اهداف مراحل اساسيه وسائل تجربه نشاط انشطه مكونات "
    "كفايه تمارين تمرين تقييم دعم علاج ادماج منهجيه محتوي مفاهيم سند تعليمه مذكره مقطع "
    "طن مليون الف مليار دينار "
    "module leçon lecon séance seance activité activite activités objectif objectifs "
    "exercice exercices évaluation evaluation chapitre titre page suivi réalisée thème".split()
)

TokenCounter = Callable[[str], int]


@dataclass
class Chunk:
    chunk_id: str
    doc_id: str
    text: str
    book_title: str
    unit: str
    chapter: str  # leçon (ou unité si aucune leçon n'est détectée)
    grade: str
    grade_num: int
    subject: str
    category: str
    lang: str
    page: int  # première page du fragment
    page_end: int
    url: str

    def payload(self) -> dict:
        return asdict(self)


def heading_of(line: str) -> tuple[str, str] | None:
    """('unit' | 'lesson', intitulé) si la ligne est un titre, sinon None.

    L'intitulé est débarrassé du numéro de page final et de la ponctuation.
    """
    if len(line) > MAX_HEADING_CHARS:
        return None
    kind = "lesson" if LESSON_HEADING.match(line) else "unit" if UNIT_HEADING.match(line) else None
    if kind is None:
        return None
    title = re.sub(r"[\s\d\"'«».:：\-–]+$", "", line).strip(" :：-–\"'«»")
    return kind, re.sub(r"\s*[:：]\s*", " : ", title)


def _normalize(text: str) -> str:
    return _DIACRITICS.sub("", text).translate(_ARABIC_FORMS).lower()


def title_words(title: str) -> list[str]:
    """Mots importants d'un titre (sans « الموضوع : », mots vides ni mots génériques)."""
    words = []
    for word in re.findall(r"[^\W\d_]{3,}", _TITLE_KEYWORD.sub("", _normalize(title))):
        stem = word[2:] if word.startswith("ال") and len(word) > 4 else word
        stem = stem[3:] if stem.startswith("وال") and len(stem) > 5 else stem
        if word not in _STOPWORDS and stem not in _GENERIC and word not in _GENERIC:
            words.append(stem)
    return words


def title_supported(title: str, text: str) -> bool:
    """Le texte reprend au moins la moitié des mots importants du titre."""
    words = title_words(title)
    if not words:
        return False
    norm = _normalize(text)
    return sum(w in norm for w in words) >= max(1, round(TITLE_MIN_SHARE * len(words) + 0.01))


def checked_title(title: str, title_page: int, text: str, page: int) -> str:
    """Le titre s'il est fiable pour ce fragment, sinon « » (mieux vaut ne rien citer)."""
    if not title or not title_words(title):
        return ""  # vide ou générique (« الدرس : الدرس », « الوحدة : ألف طن »)
    if page - title_page <= TITLE_NEAR_PAGES or title_supported(title, text):
        return title
    return ""


def _sections(pages: list[dict]) -> list[tuple[str, str, list[tuple[str, int]]]]:
    """Regroupe les lignes nettoyées par section (unité, leçon) — voir la doc du module."""
    unit = lesson = ""
    sections: list[tuple[str, str, list[tuple[str, int]]]] = [("", "", [])]
    pending: tuple[str, str] | None = None  # titre réduit au mot-clé : intitulé à la ligne suivante

    def start(kind: str, title: str) -> bool:
        nonlocal unit, lesson
        if (kind == "unit" and title == unit) or (kind == "lesson" and title == lesson):
            return False  # en-tête de page répété
        if kind == "unit":
            unit, lesson = title, ""
        else:
            lesson = title
        sections.append((unit, lesson, []))
        return True

    for page in pages:
        for line in clean(page["text"]).splitlines():
            if pending:
                kind, keyword = pending
                pending = None
                if start(kind, f"{keyword} : {line}"):
                    sections[-1][2].append((keyword, page["page"]))
            elif heading := heading_of(line):
                kind, title = heading
                if len(title.split()) <= 1:
                    pending = heading
                    continue
                if not start(kind, title):
                    continue  # on n'indexe pas les en-têtes répétés
            sections[-1][2].append((line, page["page"]))
    return sections


def _windows(
    lines: list[tuple[str, int]], count: TokenCounter
) -> Iterable[tuple[list[tuple[str, int]], int]]:
    """Regroupe des lignes (texte, page) en fenêtres de ≈ CHUNK_TOKENS avec chevauchement."""
    window: list[tuple[str, int, int]] = []  # (texte, page, tokens)
    size = 0
    for text, page in lines:
        n = count(text)
        if n > config.CHUNK_TOKENS:  # ligne très longue : on la coupe en morceaux de mots
            if window:
                yield [(t, p) for t, p, _ in window], size
                window, size = [], 0
            words = text.split()
            step = max(1, len(words) * config.CHUNK_TOKENS // n)
            parts = [" ".join(words[i : i + step]) for i in range(0, len(words), step)]
            yield from _windows([(p, page) for p in parts], count)
            continue
        if size + n > config.CHUNK_TOKENS and window:
            yield [(t, p) for t, p, _ in window], size
            # chevauchement : on reprend les dernières lignes (≈ CHUNK_OVERLAP tokens)
            kept: list[tuple[str, int, int]] = []
            kept_size = 0
            for item in reversed(window):
                if kept_size >= config.CHUNK_OVERLAP:
                    break
                kept.insert(0, item)
                kept_size += item[2]
            window, size = kept, kept_size
        window.append((text, page, n))
        size += n
    if window:
        yield [(t, p) for t, p, _ in window], size


def chunk_document(doc: Document, pages: list[dict], count: TokenCounter) -> list[Chunk]:
    chunks: list[Chunk] = []
    current_unit, unit_page = "", 0
    for unit, lesson, lines in _sections(pages):
        if not lines:
            continue
        # Page du titre : la section commence par la ligne de titre.
        if unit != current_unit:
            current_unit, unit_page = unit, lines[0][1]
        lesson_page = lines[0][1]
        for window, size in _windows(lines, count):
            if size < config.CHUNK_MIN_TOKENS:
                continue
            text = "\n".join(t for t, _ in window)
            page = window[0][1]
            unit_title = checked_title(unit, unit_page, text, page)
            lesson_title = checked_title(lesson, lesson_page, text, page)
            chunks.append(
                Chunk(
                    chunk_id=f"{doc.doc_id}-{len(chunks):04d}",
                    doc_id=doc.doc_id,
                    text=text,
                    book_title=doc.title,
                    unit=unit_title,
                    chapter=lesson_title or unit_title,
                    grade=doc.grade,
                    grade_num=config.grade_number(doc.grade),
                    subject=doc.subject,
                    category=doc.category,
                    lang=doc.lang,
                    page=window[0][1],
                    page_end=window[-1][1],
                    url=doc.url,
                )
            )
    return chunks


def bge_token_counter() -> TokenCounter:
    """Compte les tokens avec le tokenizer de bge-m3 (le même que pour les embeddings)."""
    from transformers import AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(config.EMBEDDING_MODEL)
    return lambda text: len(tokenizer.encode(text, add_special_tokens=False))
