# KidAI : commandes de reproduction (étape 10). « make » n'est pas fourni avec Windows :
# winget install GnuWin32.Make (ou scoop install make), ou scripts\evaluate.ps1 qui fait la même chose.
ifeq ($(OS),Windows_NT)
PYTHON ?= .venv/Scripts/python
else
PYTHON ?= .venv/bin/python
endif

.PHONY: evaluate evaluate-cache

# Rapport docs/evaluation/etape10_evaluation.md à partir du cache du test (quelques secondes).
evaluate:
	$(PYTHON) -m ml.eval.evaluate

# Recalcule le cache du test avec Ollama (≈ 1 h 30, backend arrêté) ; reprend où il s'est arrêté.
evaluate-cache:
	$(PYTHON) -m ml.eval.cache questions
	$(PYTHON) -m ml.eval.cache inputs
	$(PYTHON) -m ml.eval.cache answers
	$(PYTHON) -m ml.eval.cache judge
