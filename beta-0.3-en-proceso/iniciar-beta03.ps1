$ErrorActionPreference = "Stop"
$root = $PSScriptRoot
$python = Join-Path $root "servidor\.venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $python)) {
    $python = "C:\Users\DELL\Downloads\PunoEnMovimiento\PunoEnMovimiento\servidor\.venv\Scripts\python.exe"
}
if (-not (Test-Path -LiteralPath $python)) {
    Write-Host "Crea un entorno virtual en servidor\.venv e instala servidor\requirements.txt."
    exit 1
}
& $python (Join-Path $root "servidor\iniciar_beta03.py")
