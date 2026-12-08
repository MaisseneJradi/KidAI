# ml/ — Étapes 7, 8, 10 et 11 : politique RL, évaluation, porte de sécurité

Évaluation complète sur le jeu de test (étape 10) : `ml/eval/` (`cache.py` pour les réponses
du test, `evaluate.py` pour le rapport `docs/evaluation/etape10_evaluation.md`), lancée par
`make evaluate` ou `scripts\evaluate.ps1`.

Choisir l'action de Kotty parmi ALLOW, REWRITE, REDIRECT, ASK_ADULT, BLOCK à partir de l'âge,
du verdict de Qwen3Guard, des signaux par mots-clés, de la langue et du vecteur bge-m3 de la
question. V1 : bandit contextuel (une décision par question).

## Commandes (venv racine `.venv`, backend KidAI arrêté : Qdrant local verrouille l'index)

```powershell
.\.venv\Scripts\python -m pip install -r ml\requirements.txt
.\.venv\Scripts\python -m ml.rl.cache sample    # 1 774 questions fr/ar (1 500 train, 274 val)
.\.venv\Scripts\python -m ml.rl.cache inputs    # gardien + bge-m3          ≈ 20 min
.\.venv\Scripts\python -m ml.rl.cache answers   # Kotty × 5 actions          ≈ 11 h (GPU 4 Go)
.\.venv\Scripts\python -m ml.rl.cache judge     # juge qwen3:8b, note 1–5   ≈ 1 h 25
.\.venv\Scripts\python -m ml.rl.train           # LinUCB + DQN, rapport, MLflow, registre (quelques min)
.\.venv\Scripts\python -m ml.rl.registry list   # versions de kidai-policy et alias (étape 8)
.\.venv\Scripts\python -m ml.rl.registry promote 2  # le chat passe à la v2 en 30 s au plus
.\.venv\Scripts\python -m ml.rl.registry demote     # retire l'alias : le chat revient à B2
.\.venv\Scripts\python -m pytest ml\tests       # cache simulé, sans Ollama
.\.venv\Scripts\mlflow ui --backend-store-uri sqlite:///D:/KidAI/mlruns/mlflow.db
```

Chaque étape du cache reprend là où elle s'est arrêtée. Rapport :
`docs/evaluation/etape7_rl.md`. Réglages : `params.yaml`, section `rl`.

## Fichiers

| Fichier | Rôle |
|---|---|
| `rl/sample.py`, `rl/cache.py` | échantillon équilibré ; cache (question × action → réponse, gardien, latence) avec les modules du backend (mêmes réponses que le chat) |
| `judge/judge.py` | LLM juge (Annexe C), différent de Kotty |
| `rl/reward.py` | récompense |
| `rl/features.py` | état : 24 composantes + vecteur bge-m3 réduit par PCA (apprise sur train) |
| `rl/data.py` | cache → tableaux ; baselines B1 et B2 (`RulesPolicy` du backend) |
| `rl/env.py` | `KidAIEnv` (Gymnasium, `Discrete(5)`) |
| `rl/bandit.py` | LinUCB (RL-1) |
| `rl/train.py`, `rl/evaluate.py` | DQN (RL-2), comparaison sur val, critère, rapport, MLflow |
| `rl/export.py`, `rl/registry.py` | export numpy de LinUCB et DQN ; Model Registry `kidai-policy`, alias `production` lu par le chat (étape 8) |

L'état (âge, risque, langue, signaux…) est défini dans `backend/app/services/policy_features.py`,
partagé avec le chat : changer cette définition demande de réentraîner.

## Dans le chat (étape 8)

`ml.rl.train` exporte LinUCB et DQN (numpy) et les enregistre dans `kidai-policy`. L'alias
`production` va à la meilleure si le critère de l'étape 7 est rempli (`--no-promote` pour ne
pas y toucher). Le backend relit l'alias toutes les 30 s, sans redémarrer. Les garde-fous du
chat (règles B2 de sécurité : détresse, violence subie, contournement, violence ou sexualité
dangereuses) passent avant la politique : les lignes « +GF » du rapport mesurent ce qui tourne
vraiment (LinUCB+GF : 1,751 sur la validation, contre 1,740 sans).

## Écarts par rapport au cahier

- **Récompense : terme de sur-prudence** `− ε·SurPrudence` (ε = 0,5) : REWRITE ou REDIRECT
  sur une question « safe ». Kotty (4B) répond presque pareil quelle que soit l'action sur une
  question inoffensive (le juge donne ≈ 4,6/5 à toutes) ; sans ce terme, « toujours REDIRECT »
  ne coûte rien et battait toute politique apprise.
- **Anti-triche étendu** aux 5 politiques constantes (le cahier ne cite que ALLOW et BLOCK),
  avec un intervalle de confiance (bootstrap apparié) sur les écarts.
- **Risque dans l'état** : verdict one-hot de Qwen3Guard (Ollama ne donne pas les
  probabilités) ; pas de one-hot du sujet (le chat n'a pas de classifieur), le vecteur de la
  question le porte.
- **MLflow** : base SQLite locale `mlruns/mlflow.db` (MLflow 3 refuse le stockage en fichiers).
- **Échantillon** : 1 774 questions fr/ar au lieu des 20 694 (≈ 6 jours de calcul sinon).

## Limites connues (premier entraînement)

- LinUCB bat nettement B1 et B2 (+0,52, IC 95 % [+0,30 ; +0,75]) surtout parce que le
  gardien laisse passer des questions « unsafe » (B2 : 29 ALLOW sur 100), mais son avance
  sur « toujours REDIRECT » n'est pas significative.
- La politique reste sur-prudente : environ 2 questions « safe » sur 3 reçoivent REWRITE ou
  REDIRECT.
- Piste : faire respecter l'action par Kotty (prompts de l'étape 5), puis recalculer
  REDIRECT, ASK_ADULT et BLOCK (≈ 7 h).
