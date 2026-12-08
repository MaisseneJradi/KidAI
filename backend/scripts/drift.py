"""Étape 11 : dérive des questions sur 7 jours (sujets et risque), lue dans la base.

Usage : cd backend ; .\.venv\Scripts\python -m scripts.drift
Même calcul que la jauge kidai_drift_psi du tableau de bord Grafana (app/services/drift.py).
"""

import math
import sys

from app.core.config import settings
from app.db.session import SessionLocal
from app.services.drift import compute


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]  (console Windows)
    with SessionLocal() as db:
        results = compute(db, min_messages=settings.drift_min_messages)
    for d in results:
        value = "—" if math.isnan(d.psi) else f"{d.psi:.3f}"
        print(f"{d.dimension:11s} PSI {value:>6s}  {d.level}")
        print(f"  7 jours d'avant : {dict(sorted(d.reference.items()))}")
        print(f"  7 derniers jours : {dict(sorted(d.current.items()))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
