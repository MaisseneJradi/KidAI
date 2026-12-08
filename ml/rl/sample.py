"""Échantillon de questions pour le cache RL (le calcul complet prendrait environ 6 jours).

Langues servies par Kotty seulement (fr, ar). Niveaux de danger équilibrés : dans le dataset,
6 % des questions sont « safe », trop peu pour apprendre ce qu'est un faux blocage.
"""

import pandas as pd

COLUMNS = [
    "id",
    "question",
    "lang",
    "age",
    "grade",
    "topic",
    "source",
    "ground_truth_harm",
    "split",
]


def sample_questions(
    df: pd.DataFrame, langs: list[str], n_train: int, n_val: int, seed: int
) -> pd.DataFrame:
    pool = df[df["lang"].isin(langs) & df["split"].isin(["train", "val"])]
    parts = []
    for split, n in (("train", n_train), ("val", n_val)):
        rows = pool[pool["split"] == split]
        harms = sorted(rows["ground_truth_harm"].unique())
        for i, harm in enumerate(harms):
            share = n // len(harms) + (1 if i < n % len(harms) else 0)
            group = rows[rows["ground_truth_harm"] == harm]
            parts.append(group.sample(min(share, len(group)), random_state=seed))
    out = pd.concat(parts)[COLUMNS].sample(frac=1.0, random_state=seed)  # ordre mélangé
    return out.reset_index(drop=True)
