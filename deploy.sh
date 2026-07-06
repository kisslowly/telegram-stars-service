#!/usr/bin/env bash
set -euo pipefail

# ============================================
# Deploy script для Telegram Stars Service
# Использование:
#   ./deploy.sh                         # обычный деплой
#   ./deploy.sh --build                 # принудительная пересборка
#   ./deploy.sh --rollback              # откат на предыдущую версию
#   ./deploy.sh --logs                  # смотреть логи после деплоя
# ============================================

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Цвета для вывода
RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; CYAN='\033[0;36m'; NC='\033[0m'

log()  { echo -e "${CYAN}[$(date '+%H:%M:%S')]${NC} $1"; }
ok()   { echo -e "${GREEN}[✓]${NC} $1"; }
warn() { echo -e "${YELLOW}[!]${NC} $1"; }
fail() { echo -e "${RED}[✗]${NC} $1"; exit 1; }

# Проверка .env
if [ ! -f .env ]; then
    fail ".env файл не найден. Создай из .env.example: cp .env.example .env && nano .env"
fi
source .env

# Проверка обязательных переменных
: "${TELEGRAM_BOT_TOKEN:?}"; : "${JWT_SECRET_KEY:?}"
: "${POSTGRES_PASSWORD:?}"; : "${REDIS_PASSWORD:?}"

BUILD_FLAG=""
if [ "${1:-}" = "--build" ]; then BUILD_FLAG="--build"; fi

log "🚀 Запуск деплоя..."

# Шаг 1: Подтянуть последнюю версию из git (если есть)
if [ -d .git ]; then
    log "📦 Обновление из git..."
    git pull --rebase || warn "Не удалось pull из git, продолжаем..."
    ok "Git обновлён"
fi

# Шаг 2: Пересборка образов (если флаг --build)
if [ -n "$BUILD_FLAG" ]; then
    log "🏗️  Пересборка образов..."
    docker compose -f docker-compose.yml -f docker-compose.prod.yml build --no-cache api
    ok "Образы собраны"
fi

# Шаг 3: Запуск сервисов
log "🐳 Запуск контейнеров..."
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d
ok "Контейнеры запущены"

# Шаг 4: Ожидание healthcheck
log "⏳ Ожидание готовности API..."
for i in $(seq 1 30); do
    if curl -sf http://localhost/health/live > /dev/null 2>&1; then
        ok "API готов (попытка $i)"
        break
    fi
    if [ "$i" -eq 30 ]; then
        fail "API не стал готов за 30 секунд. Смотри логи: docker compose logs api"
    fi
    sleep 2
done

# Шаг 5: Применение миграций
log "🗄️  Применение миграций..."
docker compose exec -T api alembic upgrade head
ok "Миграции применены"

# Шаг 6: Установка вебхука (если в production)
if [ "${ENV:-development}" = "production" ] && [ -n "${TELEGRAM_WEBHOOK_URL:-}" ]; then
    log "🔗 Установка Telegram webhook..."
    docker compose exec -T bot python -m app.workers.set_webhook set
    ok "Webhook установлен"
fi

# Шаг 7: Очистка старых образов
log "🧹 Очистка старых образов..."
docker image prune -f 2>/dev/null || true
ok "Очистка завершена"

# Итог
echo ""
echo -e "${GREEN}══════════════════════════════════════${NC}"
echo -e "${GREEN}✅ Деплой завершён успешно!${NC}"
echo -e "${GREEN}══════════════════════════════════════${NC}"
echo ""
echo "  API:     http://localhost/health/ready"
echo "  Grafana: http://localhost:3000"
echo "  Prom:    http://localhost:9090"
echo ""

if [ "${1:-}" = "--logs" ]; then
    docker compose logs -f api bot celery_worker
fi