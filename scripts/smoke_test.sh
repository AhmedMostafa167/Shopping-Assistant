#!/usr/bin/env bash
# Start the API, its database and Nginx from this checkout and check that the stack serves:
# every Uvicorn worker started (a race in startup code crashed most of them on a fresh
# database), and the API is ready directly and through Nginx.
#
# Needs a .env (cp .env.example .env; placeholder API keys are enough, since startup calls no
# model provider). Run from the repository root; CI runs it on every push and pull request.
# Set COMPOSE_PROJECT_NAME to run it beside another copy of the stack.
set -euo pipefail

WORKERS=4
compose=(docker compose --env-file .env -f docker/docker-compose.yml)

"${compose[@]}" up -d --wait --wait-timeout 240 fastapi nginx

echo "ready, direct:      $(curl -fsS http://localhost:8000/health/ready)"
echo "ready, via Nginx:   $(curl -fsS http://localhost/health/ready)"

logs=$("${compose[@]}" logs fastapi)
# Uvicorn restarts a worker that dies, so a crash can hide behind a full count of started
# workers: check for failures as well.
failed=$(grep -c "Application startup failed" <<<"$logs" || true)
started=$(grep -c "Application startup complete" <<<"$logs" || true)
if [ "$failed" -ne 0 ] || [ "$started" -ne "$WORKERS" ]; then
    echo "expected $WORKERS workers to start and none to fail; $started started, $failed failed" >&2
    exit 1
fi
echo "workers started:    $started of $WORKERS, none failed"
