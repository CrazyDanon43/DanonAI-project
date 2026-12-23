#!/bin/bash
# ДанонАИ 2.0 — запуск одной командой.
# Нужны Docker Desktop и Ollama: приложение и PostgreSQL в Docker,
# Ollama нативно на macOS (Metal/GPU).

set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

OLLAMA="${OLLAMA_URL_HOST:-http://127.0.0.1:11434}"
CHAT_MODEL="${CHAT_MODEL:-gemma3:4b}"
EMBED_MODEL="${EMBED_MODEL:-bge-m3}"
APP_URL="http://127.0.0.1:3010"
NO_OPEN=0
[ "${1:-}" = "--no-open" ] && NO_OPEN=1

say() { printf '\033[1;35m%s\033[0m\n' "$*"; }
warn() { printf '\033[1;33m%s\033[0m\n' "$*"; }
fail() { printf '\033[1;31m%s\033[0m\n' "$*" >&2; exit 1; }

wait_http() {
  local url="$1" seconds="$2" name="$3"
  for _ in $(seq 1 "$seconds"); do
    if curl -fsS --max-time 2 "$url" >/dev/null 2>&1; then
      return 0
    fi
    sleep 1
  done
  warn "$name не поднялся за ${seconds}с"
  return 1
}

# ---------------------------------------------------------------- Docker
if ! docker info >/dev/null 2>&1; then
  say "Запускаю Docker Desktop…"
  if [ -d "/Applications/Docker.app" ]; then
    open -a Docker
  else
    fail "Docker Desktop не найден. Поставь: https://www.docker.com/products/docker-desktop/"
  fi
  for _ in $(seq 1 90); do
    docker info >/dev/null 2>&1 && break
    sleep 2
  done
fi
docker info >/dev/null 2>&1 || fail "Docker так и не запустился. Открой Docker Desktop руками и повтори."

# ---------------------------------------------------------------- Ollama
if ! curl -fsS --max-time 3 "$OLLAMA/api/tags" >/dev/null 2>&1; then
  say "Запускаю Ollama…"
  if [ -d "/Applications/Ollama.app" ]; then
    open -a Ollama
  elif command -v ollama >/dev/null 2>&1; then
    nohup ollama serve >/tmp/danon-ollama.log 2>&1 &
  else
    fail "Ollama не найден. Поставь: https://ollama.com/download"
  fi
  wait_http "$OLLAMA/api/tags" 60 "Ollama" || fail "Ollama не отвечает на $OLLAMA"
fi

pull_model() {
  local model="$1"
  local tags
  tags="$(curl -fsS --max-time 5 "$OLLAMA/api/tags" || true)"
  if printf '%s' "$tags" | grep -Eq "\"name\":\"(${model}|${model}:latest)\""; then
    echo "  · $model уже скачана"
    return 0
  fi
  say "Скачиваю модель $model (первый раз это долго)…"
  local ok=1
  if command -v ollama >/dev/null 2>&1; then
    ollama pull "$model" && ok=0
  fi
  if [ "$ok" -ne 0 ]; then
    curl -fsS --max-time 3600 -X POST "$OLLAMA/api/pull" \
      -H 'Content-Type: application/json' \
      -d "{\"model\":\"$model\",\"stream\":false}" >/tmp/danon-pull.json && ok=0
  fi
  if [ "$ok" -ne 0 ]; then
    warn "Не получилось скачать $model. Приложение запустится, но RAG будет в лексическом режиме."
    return 1
  fi
}

say "Проверяю модели Ollama"
pull_model "$EMBED_MODEL" || true
pull_model "$CHAT_MODEL" || true

# ---------------------------------------------------------------- Compose
if docker compose version >/dev/null 2>&1; then
  COMPOSE=(docker compose)
elif command -v docker-compose >/dev/null 2>&1; then
  COMPOSE=(docker-compose)
else
  fail "Нет docker compose. Обнови Docker Desktop."
fi

if lsof -nP -iTCP:3010 -sTCP:LISTEN >/dev/null 2>&1; then
  if ! docker ps --format '{{.Ports}}' | grep -q '3010->3010'; then
    warn "Порт 3010 уже занят (возможно, старая версия ДанонАИ)."
    warn "Останови её: lsof -ti:3010 | xargs kill"
  fi
fi

say "Собираю и запускаю контейнеры…"
"${COMPOSE[@]}" up -d --build

say "Жду, пока приложение проснётся…"
if ! wait_http "$APP_URL/api/health" 120 "ДанонАИ"; then
  echo
  warn "Логи приложения:"
  "${COMPOSE[@]}" logs --tail=80 app || true
  exit 1
fi

echo
say "Готово."
echo "  ДанонАИ:   $APP_URL"
echo "  Ollama:    $OLLAMA"
echo "  Логи:      ${COMPOSE[*]} logs -f app"
echo "  Стоп:      ./stop.sh"
echo
if [ "$NO_OPEN" -eq 0 ]; then
  open "$APP_URL" || true
fi
