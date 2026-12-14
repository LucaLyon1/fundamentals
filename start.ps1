# Lance Laya (System One local), l'API et le frontend, chacun dans sa fenêtre PowerShell.
# Usage, depuis le dossier du projet : .\start.ps1
# Fermer une fenêtre arrête le processus correspondant.

$root = $PSScriptRoot
$backend = Join-Path $root 'backend'
$frontend = Join-Path $root 'frontend'
$layaServe = Join-Path $env:LOCALAPPDATA 'laya-venv\Scripts\laya-serve.exe'

function Open-Window([string]$title, [string]$dir, [string]$command) {
    $script = "`$Host.UI.RawUI.WindowTitle = '$title'; $command"
    Start-Process powershell -WorkingDirectory $dir -ArgumentList '-NoExit', '-Command', $script
}

# Laya : facultatif. Sans lui, le Terminal l'indique et les news gardent le scoring par règles.
if (Test-Path $layaServe) {
    Open-Window 'Laya (8001)' $root "`$env:LAYA_PORT = '8001'; `$env:LAYA_HOST = '127.0.0.1'; `$env:LAYA_PRELOAD = '1'; `$env:LAYA_MODELS = 'multilingual'; & '$layaServe'"
} else {
    Write-Warning "Laya n'est pas installé : le Terminal affichera « Laya injoignable »."
    Write-Host '  Installation (une fois) :'
    Write-Host '    py -3.12 -m venv $env:LOCALAPPDATA\laya-venv'
    Write-Host '    & $env:LOCALAPPDATA\laya-venv\Scripts\pip install "laya[serve]"'
}

if (-not (Test-Path (Join-Path $backend '.venv\Scripts\Activate.ps1'))) {
    Write-Error "Venv du backend introuvable : voir backend/README.md, section Installation."
    exit 1
}
# Rapport PDF de Structuration : Chromium sans interface (Playwright). Ne télécharge rien s'il est déjà là.
& (Join-Path $backend '.venv\Scripts\python.exe') -m playwright install --only-shell chromium
if ($LASTEXITCODE -ne 0) { Write-Warning "Chromium non installé : le sous-onglet Rapport ne pourra pas générer de PDF." }
Open-Window 'API (8000)' $backend '.venv\Scripts\Activate.ps1; uvicorn app.main:app --reload'

if (-not (Test-Path (Join-Path $frontend 'node_modules'))) {
    Write-Error "Dépendances du frontend absentes : lancez « npm install » dans frontend/."
    exit 1
}
# --open : le navigateur s'ouvre sur http://localhost:5173 dès que Vite est prêt.
Open-Window 'Frontend (5173)' $frontend 'npm run dev -- --open'

$started = @(if (Test-Path $layaServe) { 'Laya (8001)' }) + 'API (8000)', 'frontend (5173)'
Write-Host "Lancé : $($started -join ', ')."
