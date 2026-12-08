from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT_DIR / ".env", extra="ignore")

    database_url: str = "postgresql+psycopg://kidai:kidai_dev@localhost:5432/kidai"
    cors_origins: list[str] = ["http://localhost:5173"]

    jwt_secret: str = "dev-insecure-change-me"
    jwt_expire_minutes: int = 60 * 24 * 7
    # Clé Fernet (chiffrement des données sensibles de l'enfant, NF-06).
    data_encryption_key: str = ""

    # LLM local (Ollama). Le frontend n'appelle jamais le modèle directement.
    # 127.0.0.1 et non localhost : sous Windows, localhost essaie d'abord IPv6 (::1) alors
    # qu'Ollama n'écoute qu'en IPv4, soit 2 s perdues à chaque nouvelle connexion.
    ollama_url: str = "http://127.0.0.1:11434"
    # qwen3:4b-instruct : pas de réflexion, ~4 s par réponse (NF-01 < 5 s).
    # Avec qwen3:4b (variante « Thinking-2507 », 45-60 s), mettre ollama_think=True : Ollama
    # sépare alors la réflexion de la réponse.
    ollama_model: str = "qwen3:4b-instruct"
    ollama_think: bool = False
    ollama_timeout_s: float = 180.0
    # Modèles gardés en mémoire entre deux questions (Ollama : 5 min par défaut, puis
    # rechargement de plusieurs secondes).
    ollama_keep_alive: str = "30m"
    ollama_num_ctx: int = 4096  # prompt + leçons (≤ 2 400 caractères) + réponse
    # Couches de Kotty sur le GPU. None : Ollama décide (prudent : sur une RTX 2050 de 4 Go il
    # en laisse 9 sur 37 au CPU, ≈ 2× plus lent). 99 : tout sur le GPU (3,1 Go mesurés).
    ollama_num_gpu: int | None = None

    # Classifieur de risque Qwen3Guard-Gen 0.6B (GGUF via Ollama), mode strict.
    guard_model: str = "hf.co/mradermacher/Qwen3Guard-Gen-0.6B-GGUF:Q8_0"
    guard_timeout_s: float = 30.0
    # 0 : sur CPU (≈ 0,2 s par contrôle) pour laisser le GPU à Kotty ; sur le même GPU de 4 Go,
    # chaque question déchargeait Kotty ou le gardien (≈ 20 s de rechargements). None : GPU.
    guard_num_gpu: int | None = 0
    guard_num_ctx: int = 2048

    # RAG sur les manuels CNP (section 12). Index : python -m rag.ingest (ou Git LFS).
    rag_enabled: bool = True
    rag_qdrant_path: Path = ROOT_DIR / "data" / "qdrant"
    rag_collection: str = "cnp_manuels"
    rag_embed_model: str = "bge-m3"  # ollama pull bge-m3 ; mêmes vecteurs que l'index
    rag_embed_gpu: bool = False  # CPU : laisse le GPU à Kotty et au gardien
    rag_timeout_s: float = 20.0
    rag_top_k: int = 4
    # Cosinus bge-m3, calibré sur 50 questions (docs/evaluation/etape6_rag.md, scripts.eval_rag) :
    # recall@4 0,80 et moins de leçons citées hors programme qu'à 0,5 (0,88 mais 40 %).
    rag_score_threshold: float = 0.55
    rag_filter_lang: bool = False
    rag_context_chars: int = 2400  # budget des leçons dans le prompt

    # Politique RL (étape 8) : version désignée par l'alias dans le Model Registry MLflow,
    # relue toutes les policy_refresh_s secondes ; repli sur les règles B2. « rules » : B2 seul.
    policy_source: Literal["mlflow", "rules"] = "mlflow"
    mlflow_tracking_uri: str = "sqlite:///" + (ROOT_DIR / "mlruns" / "mlflow.db").as_posix()
    policy_model_name: str = "kidai-policy"
    policy_alias: str = "production"
    policy_refresh_s: float = 30.0

    # Dérive sur 7 jours (étape 11) : recalcul toutes les drift_interval_s secondes (0 : jamais).
    drift_interval_s: float = 900.0
    drift_min_messages: int = 30

    # Journaux app.* envoyés à Loki (scripts\monitoring.ps1 le lance sur :3100). Vide : non.
    loki_url: str = ""
    log_level: str = "INFO"


settings = Settings()
