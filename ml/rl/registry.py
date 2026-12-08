"""Model Registry MLflow de la politique du chat (étape 8).

  python -m ml.rl.registry list          # versions de kidai-policy et alias
  python -m ml.rl.registry promote 3     # le chat utilise la version 3 (≤ 30 s, sans redémarrer)
  python -m ml.rl.registry demote        # retire l'alias : le chat revient aux règles B2

La même chose se fait dans l'interface MLflow (Models → kidai-policy → alias).
"""

import argparse
import os
import sys
from pathlib import Path

from ml import config

MODEL = "kidai-policy"
ALIAS = "production"
MLRUNS = config.ROOT / "mlruns"


def tracking_uri(tracking: Path = MLRUNS) -> str:
    return "sqlite:///" + (tracking.resolve() / "mlflow.db").as_posix()


def client(uri: str | None = None):  # type: ignore[no-untyped-def]
    os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")
    from mlflow import MlflowClient

    uri = uri or tracking_uri()
    return MlflowClient(tracking_uri=uri, registry_uri=uri)


def register(mlflow_client, run_id: str, artifact_path: str, tags: dict[str, str]) -> str:  # type: ignore[no-untyped-def]
    """Nouvelle version de kidai-policy pointant vers l'artefact de l'exécution."""
    from mlflow.exceptions import MlflowException

    try:
        mlflow_client.get_registered_model(MODEL)
    except MlflowException:
        mlflow_client.create_registered_model(
            MODEL, description="Politique du chat KidAI (étapes 7-8), format ml/rl/export.py"
        )
    run = mlflow_client.get_run(run_id)
    mv = mlflow_client.create_model_version(
        MODEL, source=f"{run.info.artifact_uri}/{artifact_path}", run_id=run_id, tags=tags
    )
    return str(mv.version)


def promote(mlflow_client, version: str, alias: str = ALIAS) -> None:  # type: ignore[no-untyped-def]
    mlflow_client.set_registered_model_alias(MODEL, alias, version)


def demote(mlflow_client, alias: str = ALIAS) -> None:  # type: ignore[no-untyped-def]
    mlflow_client.delete_registered_model_alias(MODEL, alias)


def describe(mlflow_client) -> list[str]:  # type: ignore[no-untyped-def]
    aliases = {}
    for alias, version in mlflow_client.get_registered_model(MODEL).aliases.items():
        aliases.setdefault(str(version), []).append(alias)
    lines = []
    for mv in sorted(
        mlflow_client.search_model_versions(f"name='{MODEL}'"), key=lambda m: int(m.version)
    ):
        tags = ", ".join(f"{k}={v}" for k, v in sorted(mv.tags.items()))
        names = aliases.get(str(mv.version))
        mark = f"  ← {', '.join(names)}" if names else ""
        lines.append(f"v{mv.version}  {tags}{mark}")
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    p = sub.add_parser("promote")
    p.add_argument("version")
    sub.add_parser("demote")
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]  (console Windows)
    c = client()
    if args.cmd == "promote":
        promote(c, args.version)
    elif args.cmd == "demote":
        demote(c)
    print("\n".join(describe(c)) or "Aucune version enregistrée : python -m ml.rl.train")
    return 0


if __name__ == "__main__":
    sys.exit(main())
