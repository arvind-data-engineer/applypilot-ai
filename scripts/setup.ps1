# ApplyPilot AI - local development setup (Windows PowerShell)
# Run from the repository root:
#   powershell -ExecutionPolicy Bypass -File scripts\setup.ps1

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot

Write-Host "ApplyPilot AI setup" -ForegroundColor Cyan

# Environment files (never overwrite existing local configuration)
$envPath = Join-Path $Root ".env"
if (-not (Test-Path $envPath)) {
    Copy-Item (Join-Path $Root ".env.example") $envPath
    Write-Host "Created .env from .env.example. Replace placeholder passwords before starting services."
} else {
    Write-Host ".env already exists. It was not changed."
}

$frontendEnvPath = Join-Path $Root "frontend\.env.local"
if (-not (Test-Path $frontendEnvPath)) {
    Set-Content -Path $frontendEnvPath -Value "NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000/api/v1"
    Write-Host "Created frontend\.env.local."
} else {
    Write-Host "frontend\.env.local already exists. It was not changed."
}

# Backend virtual environment and dependencies
$venvDir = Join-Path $Root "backend\.venv"
if (-not (Test-Path $venvDir)) {
    python -m venv $venvDir
    Write-Host "Created backend virtual environment."
}

$python = Join-Path $venvDir "Scripts\python.exe"
& $python -m pip install --upgrade pip
& $python -m pip install -r (Join-Path $Root "backend\requirements-dev.txt")

# Frontend dependencies
Push-Location (Join-Path $Root "frontend")
try {
    npm install
} finally {
    Pop-Location
}

Write-Host ""
Write-Host "Setup complete." -ForegroundColor Green
Write-Host "Next steps:"
Write-Host "  1. Edit .env and replace the placeholder passwords."
Write-Host "  2. docker compose up -d"
Write-Host "  3. cd backend; .\.venv\Scripts\Activate.ps1; alembic upgrade head"
Write-Host "  4. uvicorn app.main:app --reload --host 127.0.0.1 --port 8000"
Write-Host "  5. In another terminal: cd frontend; npm run dev"
