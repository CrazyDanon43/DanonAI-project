#!/bin/bash
# Остановка ДанонАИ. Данные (data/ и том PostgreSQL) не удаляются.

set -uo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

say() { printf '\033[1;35m%s\033[0m\n' "$*"; }
warn() { printf '\033[1;33m%s\033[0m\n' "$*"; }

if docker compose version >/dev/null 2>&1; then
  COMPOSE=(docker compose)
elif command -v docker-compose >/dev/null 2>&1; then
  COMPOSE=(docker-compose)
else
  COMPOSE=()
fi

if [ ${#COMPOSE[@]} -gt 0 ] && docker info >/dev/null 2>&1; then
  say "Останавливаю контейнеры…"
  "${COMPOSE[@]}" down --remove-orphans || warn "Не получилось сделать docker compose down"
else
  warn "Docker не запущен — контейнеры уже стоят."
fi

if [ "${KEEP_OLLAMA:-0}" != "1" ]; then
  say "Закрываю Ollama…"
  osascript -e 'tell application "Ollama" to quit' >/dev/null 2>&1 || true
  lsof -nP -tiTCP:11434 -sTCP:LISTEN 2>/dev/null | xargs kill 2>/dev/null || true
fi

if [ "${1:-}" = "--all" ]; then
  say "Закрываю Docker Desktop… (образы и данные останутся)"
  osascript -e 'tell application "Docker" to quit' >/dev/null 2>&1 || true
fi

echo
say "Всё остановлено. Данные в ./data и том pgdata на месте."
if [ "${1:-}" != "--all" ]; then
  echo "Docker Desktop оставлен запущенным, чтобы следующий ./start.sh был быстрее."
  echo "Хочешь погасить и его: ./stop.sh --all"
fi
