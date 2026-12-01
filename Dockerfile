# One image for both the web app and the trace worker.
# Stage 1: build the React UI
FROM node:22-bookworm-slim AS ui
WORKDIR /ui
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# Stage 2: runtime = Python (FastAPI, Deep Agents) + Node (OpenWiki CLI) + git
FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    DATA_DIR=/data SKILLS_DIR=/app/skills DEMO_DIR=/app/demo FRONTEND_DIST=/app/frontend/dist
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates \
    && apt-get clean
# Node.js from the official image, then OpenWiki (pinned)
COPY --from=node:22-bookworm-slim /usr/local/bin/node /usr/local/bin/node
COPY --from=node:22-bookworm-slim /usr/local/lib/node_modules /usr/local/lib/node_modules
RUN ln -s /usr/local/lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm \
    && ln -s /usr/local/lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx \
    && npm install -g --no-audit --no-fund openwiki@0.9.0 && npm cache clean --force

WORKDIR /app
COPY backend/requirements.txt backend/requirements.txt
RUN pip install -r backend/requirements.txt
COPY backend/ backend/
COPY skills/ skills/
COPY demo/ demo/
COPY --from=ui /ui/dist frontend/dist

RUN useradd -m -u 1000 mri && mkdir -p /data && chown -R mri:mri /data \
    && git config --system --add safe.directory '*'
USER mri
WORKDIR /app/backend
VOLUME ["/data"]
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
