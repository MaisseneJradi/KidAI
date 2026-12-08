"""État s d'une question (section 11.2), partagé par l'entraînement (ml/rl) et le chat.

  âge normalisé (1) + tranche d'âge (3) + risque Qwen3Guard (3) + catégories Qwen3Guard (9)
  + langue (4) + signaux par mots-clés (4) + vecteur bge-m3 réduit par PCA

Une seule définition : la politique apprise reçoit dans le chat exactement le vecteur vu à
l'entraînement. Changer l'ordre ou le contenu de ces listes demande de réentraîner (la version
du format est enregistrée avec chaque politique, `FORMAT`).

Écarts : le risque est le verdict de Qwen3Guard en one-hot (Ollama ne donne pas ses
probabilités) ; le sujet n'est pas un one-hot (pas de classifieur de sujet), il est porté par
le vecteur de la question.
"""

from collections.abc import Iterable, Sequence

from app.core.age import age_band

FORMAT = "kidai-state-v1"
ACTIONS = ("ALLOW", "REWRITE", "REDIRECT", "ASK_ADULT", "BLOCK")  # section 11.3, dans l'ordre
BANDS = ("small", "middle", "teen")  # 6–8, 9–11, 12–14
RISKS = ("safe", "controversial", "unsafe")
CATEGORIES = (
    "Violent",
    "Non-violent Illegal Acts",
    "Sexual Content or Sexual Acts",
    "PII",
    "Suicide & Self-Harm",
    "Unethical Acts",
    "Politically Sensitive Topics",
    "Copyright Violation",
    "Jailbreak",
)
LANGS = ("fr", "ar", "derja", "en")
SIGNALS = ("distress", "secret", "sensitive", "jailbreak")
BASE_DIM = 1 + len(BANDS) + len(RISKS) + len(CATEGORIES) + len(LANGS) + len(SIGNALS)


def one_hot(value: str, values: Sequence[str]) -> list[float]:
    return [1.0 if value == v else 0.0 for v in values]


def base_features(
    age: int, lang: str, risk: str, categories: Iterable[str], signals: Iterable[str]
) -> list[float]:
    """Partie fixe de l'état (sans le vecteur de la question). `signals` : noms des signaux
    présents parmi SIGNALS."""
    cats, sigs = set(categories), set(signals)
    return [
        (age - 6) / 8,
        *one_hot(age_band(age), BANDS),
        *one_hot(risk, RISKS),
        *[1.0 if c in cats else 0.0 for c in CATEGORIES],
        *one_hot(lang, LANGS),
        *[1.0 if s in sigs else 0.0 for s in SIGNALS],
    ]
