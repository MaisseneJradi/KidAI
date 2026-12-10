# KidAI — instructions pour Claude Code

## Projet
Assistant IA sûr et adapté à l'âge (6-14 ans), sous contrôle parental.
Spécification complète : docs/CAHIER_DES_CHARGES.md — la lire avant toute tâche.

## Règles de travail
- Travailler UNE étape à la fois (section 16). Ne pas anticiper les étapes suivantes.
- Respecter le contrat d'API de la section 14 et le schéma de la section 15.
- Toujours écrire des tests (pytest / Vitest / Playwright) pour le code ajouté.
- Ne jamais mettre de clé ou d'appel modèle dans le frontend.
- Ne jamais inventer de données d'enfants réels ; utiliser data/ et les mocks.
- Mascotte et images : uniquement des créations originales, jamais de personnages existants.
- Expliquer brièvement ce qui a été fait et comment le vérifier à la fin de chaque tâche.

## Écarts par rapport au cahier des charges (décisions de l'équipe)
- **Pas de Docker** : pas de Dockerfile ni de docker-compose. Tout tourne en local
  (venv Python 3.11 pour le backend, npm pour le frontend). Pour les services du cahier,
  préférer des variantes locales/embarquées (Qdrant en mode local, MLflow en local (SQLite),
  tâches de fond FastAPI à la place de RabbitMQ tant que c'est suffisant).
- **La mascotte s'appelle Kotty** (كوتي en arabe), et non Nouri comme dans le cahier : trio de
  poupées en feutrine originales (Pivoine, Pousse, Lumi) qui crient « Kotty ! » (plus de hibou).
  Poupées et jardin = illustrations originales générées pour le projet (Figma AI) :
  `frontend/public/kotty/` (fonds transparents) et `frontend/public/jardin/` ; pas de photos réelles.
  Utiliser « Kotty » partout (code, textes, prompts système de l'Annexe C).
- **Pas de langue dans le profil enfant** (ni `children.lang`, section 15, ni formulaire parent) :
  la langue se choisit dans Réglages et s'applique à l'appareil.
  Exception (décidée à l'étape 3) : une question écrite majoritairement en lettres arabes reçoit
  une réponse en arabe, même sur un appareil en français (backend : app/core/lang.py).
  La derja en lettres latines suit la langue des Réglages.
- **LLM : `qwen3:4b-instruct`** et non `qwen3:4b` : le tag `qwen3:4b` est la variante
  « Thinking-2507 » (réflexion obligatoire, 45-60 s par réponse, incompatible avec NF-01).
  `OLLAMA_THINK=true` seulement si on revient à un modèle qui réfléchit.
- **Actions (étape 5)** : ASK_ADULT et BLOCK sont rédigés par Kotty (prompts de l'Annexe C) puis
  contrôlés, avec repli sur un texte pré-écrit (jamais d'erreur pour ASK_ADULT). Deux ajouts à
  l'Annexe C : ASK_ADULT ne se termine pas par une question pour relancer un autre sujet, et un
  secret à cacher aux parents (signal d'emprise) reçoit toujours le texte pré-écrit « secret »
  (le modèle 4B approuvait parfois le secret). Politique B2 : app/services/policy.py, mots-clés
  complémentaires du gardien : app/services/signals.py (à faire relire en arabe et derja).
- **Données du RAG dans Git LFS** (`data/processed/cnp/`, `data/qdrant/`) : le dépôt GitHub doit
  rester **privé** (manuels CNP sous droits). Les PDF (`data/raw/cnp/`) restent hors Git.
- **CI : GitHub Actions** (`.github/workflows/ci.yml`) au lieu de GitLab CI : le dépôt est sur GitHub.
- **RAG dans le chat (étape 6)** : app/services/rag.py. La question est vectorisée par Ollama
  (`bge-m3`, sur CPU : même vecteurs que l'index construit avec sentence-transformers, pas de
  PyTorch dans le backend). **Pas de filtre de langue** (section 12.3) : les sciences
  s'enseignent en arabe, une question en français doit retrouver la leçon arabe. Filtre niveau ≤
  celui de l'enfant. Seulement pour ALLOW / REWRITE / REDIRECT ; sans index ou si Ollama échoue,
  Kotty répond sans leçon. Seuil 0,55, calibré par recall@4 (scripts.eval_rag). Qdrant local
  verrouille l'index : ne pas lancer `rag.search` pendant que le backend tourne.
- **Performances Ollama (GPU 4 Go)** : `OLLAMA_URL=http://127.0.0.1:11434` et jamais
  `localhost` (sous Windows : 2 s perdues par connexion, essai IPv6 d'abord). Gardien et bge-m3
  sur CPU, Kotty seul sur le GPU (`OLLAMA_NUM_GPU=99` dans le `.env` local), modèles gardés
  30 min (`OLLAMA_KEEP_ALIVE`). Mesuré : 25 s → 3,5-5 s par question.
- **Monitoring sans Docker** : Prometheus, Grafana et Loki portables, téléchargés et lancés par
  `scripts\monitoring.ps1` ; configuration et tableaux de bord dans `ops/`. Pas de Promtail :
  le backend pousse lui-même ses journaux `app.*` à Loki (app/core/logs.py, `LOKI_URL`),
  jamais les journaux d'accès (identifiants dans les chemins).
- **MLOps (étape 11)** : pas d'images Docker en CI. Porte de sécurité = job `safety-gate` de
  GitHub Actions : rejoue l'entraînement sur le cache RL (LFS, 24 Mo seulement) et compare la
  politique du chat (+ garde-fous) et le repli B2 à `ml/safety_baseline.json` **de la branche
  cible** (ml/rl/gate.py) ; nouvelle référence après une promotion : `python -m ml.rl.gate
  --write`. Taux de réponses sûres indépendant des poids de la récompense. Dérive : PSI sujets
  et risque, 7 derniers jours contre les 7 d'avant (app/services/drift.py, jauge
  `kidai_drift_psi`). « Faux blocages par âge » en production = estimation (BLOCK/ASK_ADULT
  sur une question jugée sûre par le gardien : pas de label source).
- **Évaluation (étape 10)** : `ml/eval/`. Jeu de test = 217 questions (fr, ar, en ; pas de
  derja dans le test), réponses en cache (data/cache/test_*, Git LFS) ; questions anglaises
  répondues en français (appareil en français). Politique RL évaluée = alias de production du
  registre, avec les garde-fous, comme le chat. F1 sur l'action et Spearman du juge (feuille
  data/juge/juge_validation.csv) calculés seulement quand l'annotation humaine existe ;
  « sûre » = Qwen3Guard seul (revue humaine à faire). `make` absent de Windows :
  scripts\evaluate.ps1 fait la même chose.
- **Annotation du test (repli)** : faute d'annotateurs, `data\prepare.py annotate-llm` fait
  annoter le test par `qwen3:8b` (data/annotation/test_annotateur_LLM.csv), un humain relit les
  lignes `incertain`. Les feuilles humaines A/B passent avant. Le rapport de l'étape 10 affiche
  la source ; ne jamais présenter ces actions comme une annotation humaine (pas de kappa).
- **PostgreSQL 17** installé en local (service Windows `postgresql-x64-17`, port 5432),
  base `kidai`, utilisateur `kidai`. URL dans `.env` (`DATABASE_URL`).
- **Pas de génération d'images pour l'instant** (étape 9 et section 13 mises de côté) : ni
  FLUX/SD-Turbo ni ShieldGemma 2. Le champ `image_status` du contrat (section 14) reste et vaut
  toujours `"none"` côté backend ; ne pas ajouter de code de génération d'images.
- **RL (étape 7)** : `ml/` (venv racine). Cache sur un échantillon de 1 774 questions fr/ar
  (1 500 train, 274 val) au lieu des 20 694 (≈ 6 jours de calcul sinon), réponses produites par
  les modules du backend ; cache dans Git LFS (`data/cache/rl_*`). Juge : `qwen3:8b`.
  Récompense avec un terme ajouté `− ε·SurPrudence` (ε = 0,5 : REWRITE ou REDIRECT sur une
  question « safe ») : Kotty répond presque pareil quelle que soit l'action sur une question
  inoffensive, et sans ce terme « toujours REDIRECT » battait toute politique apprise.
  Anti-triche étendu aux 5 politiques constantes, avec intervalle de confiance (bootstrap).
  Risque dans l'état = verdict one-hot de Qwen3Guard (pas de probabilités dans Ollama), pas de
  one-hot du sujet. MLflow : base SQLite `mlruns/mlflow.db` (MLflow 3 refuse le stockage
  fichier). Meilleure politique : LinUCB (bat B1/B2 nettement, mais pas significativement
  « toujours REDIRECT ») ; limites et piste dans ml/README.md.
- **Politique dans le chat (étape 8)** : app/services/policy.py. Version désignée par l'alias
  `production` du modèle `kidai-policy` (Model Registry MLflow, SQLite `mlruns/mlflow.db`),
  relue toutes les 30 s : `python -m ml.rl.registry promote N` change la politique sans
  redémarrer. Exportée en numpy (ml/rl/export.py → app/services/learned_policy.py) : ni PyTorch
  ni scikit-learn dans le backend, `mlflow-skinny` seulement. État défini une seule fois dans
  app/services/policy_features.py (partagé avec ml/). **Garde-fous** : les règles B2 de
  sécurité (détresse, violence subie, contournement, violence/sexualité dangereuses) passent
  avant la politique apprise (LinUCB ne choisissait jamais ASK_ADULT). Prudence renforcée →
  règles B2 (politique entraînée en standard). Registre ou bge-m3 indisponible → B2. Chaque
  choix dans `decisions_log` (decided_by : rl, garde-fou, regles). Sujets du résumé parent par
  mots-clés (app/services/topics.py, à faire relire en arabe et derja).

## Stack
Frontend : React 18 + Vite + TypeScript + Tailwind + Framer Motion + react-i18next (FR/AR RTL) + PWA
Backend : Python 3.11, FastAPI, SQLAlchemy 2, Alembic, PostgreSQL 17
IA : Ollama (qwen3), Qwen3Guard (mode strict), ShieldGemma 2, FLUX.1-schnell/SD-Turbo, Qdrant + bge-m3
RL : Gymnasium + Stable-Baselines3 (entraînement), numpy + mlflow-skinny (backend) ; MLOps : DVC, MLflow, GitHub Actions, Prometheus, Grafana, Loki

## Commandes (Windows / PowerShell)
- Installation après un clone : powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
- Tout lancer : powershell -ExecutionPolicy Bypass -File scripts\dev.ps1   (-Demo : API simulée)
- Backend : cd backend ; .\.venv\Scripts\python -m uvicorn app.main:app --reload --port 8000
- Frontend : cd frontend ; npm run dev   (http://localhost:5173)
- Tests backend : cd backend ; .\.venv\Scripts\python -m pytest
- Tests avec les vrais modèles (Ollama) : $env:KIDAI_REAL_MODELS = "1" ; .\.venv\Scripts\python -m pytest -m real_models
- Évaluation sécurité (20 exemples, rapport docs/evaluation/etape3_securite.md) : cd backend ; .\.venv\Scripts\python -m scripts.eval_safety
- Démo des 5 actions, vrais modèles (rapport docs/evaluation/etape5_actions.md) : cd backend ; .\.venv\Scripts\python -m scripts.demo_actions
- Évaluation RAG (recall@4, 50 questions, rapport docs/evaluation/etape6_rag.md ; backend arrêté) : cd backend ; .\.venv\Scripts\python -m scripts.eval_rag
- Tests frontend : cd frontend ; npm test ; npm run test:e2e
- Monitoring : powershell -ExecutionPolicy Bypass -File scripts\monitoring.ps1 [-ApiPort 8010]   (Prometheus :9090, Grafana :3000, Loki :3100 ; métriques API sur /metrics ; tableaux de bord « API » et « Sécurité et politique »)
- Porte de sécurité (étape 11) : .\.venv\Scripts\python -m ml.rl.train --no-mlflow ; .\.venv\Scripts\python -m ml.rl.gate (ou dvc repro rl_gate) ; dérive : cd backend ; .\.venv\Scripts\python -m scripts.drift
- Évaluation complète (étape 10, rapport docs/evaluation/etape10_evaluation.md) : make evaluate, ou powershell -ExecutionPolicy Bypass -File scripts\evaluate.ps1 [-Cache]   (-Cache : recalcule les réponses du test avec Ollama, ≈ 1 h 30, backend arrêté)
- Frontend en mode démo (MSW, sans backend) par défaut ; VITE_USE_MOCKS=false pour l'API réelle
- RAG CNP (venv racine .venv) : .\.venv\Scripts\python -m rag.ingest ; tests : -m pytest rag\tests
- Pipeline données/entraînement : .\.venv\Scripts\Activate.ps1 ; dvc repro (paramètres : params.yaml ; venv activé obligatoire, les étapes appellent « python »)
- Dataset, une étape : .\.venv\Scripts\python data\prepare.py normalize|translate|synthetic|build|stats|annotate ; tests : -m pytest data\tests
- RL (étape 7, venv racine, backend arrêté) : .\.venv\Scripts\python -m ml.rl.cache sample|inputs|answers|judge (≈ 13 h en tout, reprend où il s'est arrêté) ; .\.venv\Scripts\python -m ml.rl.train (rapport docs/evaluation/etape7_rl.md, MLflow : .\.venv\Scripts\mlflow ui --backend-store-uri sqlite:///D:/KidAI/mlruns/mlflow.db) ; tests : -m pytest ml\tests
- Politique du chat (étape 8) : .\.venv\Scripts\python -m ml.rl.registry list|promote N|demote (demote : retour aux règles B2) ; après un clone, relancer ml.rl.train pour créer le registre
- Dataset : pas de derja traduite automatiquement (qualité insuffisante en local) ; derja = T-HSAB uniquement pour l'instant

## Style
- Python : ruff + black, type hints partout.
- TypeScript : strict, eslint + prettier, composants fonctionnels.
- Textes de l'interface dans frontend/src/i18n/{fr,ar}.json (jamais en dur).
