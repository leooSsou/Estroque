#!/usr/bin/env bash
set -e

# Em ambientes em nuvem de container único (ex.: Render) sem Redis dedicado, usar fallback em memória para rate limiting
if [ -z "$REDIS_URL" ] && [ -z "$REDIS_HOST" ]; then
    export REDIS_HOST="memory"
fi

# Migrações, auto-heal e seed são executados uma única vez no lifespan do FastAPI
# (evita dois processos Python extras e queries duplicadas durante o cold start).
PORT_APP="${PORT:-8000}"
echo "🚀 Iniciando servidor FastAPI na porta ${PORT_APP}..."
exec uvicorn src.infrastructure.web.main:app --host 0.0.0.0 --port "${PORT_APP}"
