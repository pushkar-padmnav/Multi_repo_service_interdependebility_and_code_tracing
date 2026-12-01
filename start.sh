#!/usr/bin/env bash
# Build and start everything in Docker: http://localhost:8000
set -e
cd "$(dirname "$0")"
if [ ! -f .env ]; then
  cp .env.example .env
  echo "Created .env from .env.example - set SECRET_KEY, ADMIN_PASSWORD and your API key, then run again"
  exit 1
fi
docker compose up -d --build
echo "Started. Open http://localhost:8000  (logs: docker compose logs -f app worker)"
