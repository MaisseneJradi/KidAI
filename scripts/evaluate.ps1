# Equivalent de "make evaluate" sous Windows (etape 10).
#   powershell -ExecutionPolicy Bypass -File scripts\evaluate.ps1          # rapport depuis le cache
#   powershell -ExecutionPolicy Bypass -File scripts\evaluate.ps1 -Cache   # recalcule le cache (Ollama, ~1 h 30)
param([switch]$Cache)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $Root ".venv\Scripts\python.exe"
Push-Location $Root
try {
    if ($Cache) {
        foreach ($step in "questions", "inputs", "answers", "judge") {
            & $Python -m ml.eval.cache $step
            if ($LASTEXITCODE -ne 0) { throw "ml.eval.cache $step a echoue" }
        }
    }
    & $Python -m ml.eval.evaluate
    if ($LASTEXITCODE -ne 0) { throw "ml.eval.evaluate a echoue" }
} finally { Pop-Location }
