# Windows: build and start everything in Docker (Docker Desktop must be running): http://localhost:8000
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
if (-not (Test-Path .env)) {
  Copy-Item .env.example .env
  Write-Host "Created .env from .env.example - set SECRET_KEY, ADMIN_PASSWORD and your API key, then run again"
  exit 1
}
docker compose up -d --build
Write-Host "Started. Open http://localhost:8000  (logs: docker compose logs -f app worker)"
