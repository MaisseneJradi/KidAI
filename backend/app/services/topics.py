"""Sujet d'une question pour le résumé d'activité du parent (F-P04) et « Mes découvertes ».

Mots-clés en français, anglais et arabe (pas de classifieur : un appel au modèle par question
coûterait des secondes pour une simple étiquette). Les sujets sont ceux de l'interface
(frontend/src/api/types.ts, TOPICS) ; sans mot-clé reconnu : « autre » (« Curiosités »).
Mots entiers seulement (« son », « mars » ou قط dans فقط donnaient de faux sujets).
Listes à faire relire en arabe et derja, comme app/services/signals.py.
"""

import re
from typing import Literal

from app.services.signals import normalize

Topic = Literal["sciences", "espace", "animaux", "histoire", "corps", "autre"]

# Ordre = priorité : « pourquoi les dinosaures ont disparu » → animaux avant histoire.
_LATIN: dict[Topic, str] = {
    "espace": "espace planetes? etoiles? soleil lune galaxies? univers astronautes? fusees? "
    "cometes? asteroides? jupiter saturne neptune uranus space planets? stars? moon galaxy "
    "universe rockets? sun",
    "animaux": "animal animaux chiens? chats? oiseaux? poissons? dinosaures? insectes? lions? "
    "elephants? baleines? requins? serpents? abeilles? fourmis? cheval chevaux vaches? singes? "
    "tortues? papillons? animals? dogs? cats? birds? fish dinosaurs? insects? whales? sharks?",
    "corps": "corps coeur cœur cerveau sang os muscles? dents? oeil yeux peau estomac poumons? "
    "maladies? microbes? virus vaccins? medecin sommeil bebes? body heart brain blood bones? "
    "tooth teeth eyes? skin stomach sick",
    "histoire": "histoire autrefois rois? reines? pharaons? pyramides? guerres? carthage "
    "romains? hannibal chevaliers? chateaux? prehistoire independance siecles? history ancient "
    "kings? queens? pharaohs? pyramids? wars? century",
    "sciences": "sciences? ciel pluie pleut pleuvoir nuages? eau feu volcans? seismes? meteo "
    "electricite aimants? plantes? arbres? fleurs? lumiere chaleur glace vent orages? oceans? "
    "mer atomes? rain clouds? rainbows? water volcano(?:es)? plants? trees? light",
}
_ARABIC: dict[Topic, list[str]] = {
    "espace": ["الفضاء", "كوكب", "النجوم", "الشمس", "القمر", "مجرة", "الكون", "صاروخ"],
    "animaux": ["حيوان", "الحيوانات", "كلب", "قطة", "طائر", "سمكة", "ديناصور", "حشرة", "الفيل"],
    "corps": ["الجسم", "القلب", "الدماغ", "الدم", "العظام", "الاسنان", "العين", "الجلد", "المرض"],
    "histoire": ["التاريخ", "تاريخ", "فرعون", "الاهرام", "الحرب", "قرطاج", "حنبعل", "الاستقلال"],
    "sciences": ["العلوم", "المطر", "الامطار", "السحاب", "قوس قزح", "الماء", "الهواء", "بركان"],
}
# Expressions de plusieurs mots (les espaces séparent les mots de _LATIN).
_PHRASES: dict[Topic, list[str]] = {
    "espace": [r"trou noir"],
    "sciences": [r"arc.en.ciel"],
}


def _patterns(topic: Topic) -> list[re.Pattern[str]]:
    words = "|".join(_LATIN[topic].split() + _PHRASES.get(topic, []))
    return [re.compile(rf"\b(?:{words})\b")] + [
        re.compile(re.escape(normalize(w))) for w in _ARABIC[topic]
    ]


_PATTERNS: list[tuple[Topic, list[re.Pattern[str]]]] = [(t, _patterns(t)) for t in _LATIN]


def detect_topic(question: str) -> Topic:
    text = normalize(question)
    for topic, patterns in _PATTERNS:
        if any(p.search(text) for p in patterns):
            return topic
    return "autre"
