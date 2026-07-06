# Telegram Stars Service

Коммерческий сервис продажи Telegram Stars через официальные механизмы
Telegram Bot API (Telegram Payments / инвойсы в валюте `XTR`).

Реализация полностью следует архитектуре из ТЗ: FastAPI + aiogram 3 +
Celery + PostgreSQL + Redis, микросервисный слой (Order/Payment/Stars/
Notification), идемпотентность через распределённые блокировки Redis,
структурированное логирование, метрики Prometheus/Grafana, Alembic-
миграции, Docker Compose для локальной разработки.

## ⚠️ Важное ограничение, которое нужно закрыть перед продакшеном

Официальный Telegram Bot API **не предоставляет** публичного метода
"начислить N Stars произвольному пользователю" — есть только методы,
относящиеся к приёму/возврату оплаты ботом (`createInvoiceLink` с
`currency=XTR`, `answerPreCheckoutQuery`, `refundStarPayment`,
`getMyStarBalance`). Реальная доставка Stars клиенту в таких сервисах
обычно осуществляется через официальную партнёрскую программу
Telegram/Fragment API.

Это отражено в коде явно: `app/integrations/telegram.py ->
TelegramClient.deliver_stars()` — управляемая точка расширения,
которая поднимает `StarsDeliveryNotConfigured`, пока в неё не подставлен
подтверждённый на момент интеграции механизм доставки. Всё остальное
(заказы, оплата, идемпотентность, ретраи, уведомления, админка,
мониторинг) — рабочий код.

## Структура проекта

```
project/
    app/
        api/v1/           # FastAPI роутеры: orders, payments, webhook, auth, admin, system
        bot/               # aiogram 3: handlers, middlewares, keyboards, states
        core/              # config, db, redis, security, logging
        services/          # бизнес-логика: order/payment/stars/notification
        repositories/      # доступ к данным (SQLAlchemy)
        models/            # ORM-модели (users, orders, payments, stars_transactions, ...)
        schemas/           # Pydantic-схемы
        tasks/             # Celery: celery.py, payment_tasks, retry_tasks, notifications, cleanup_tasks
        workers/           # entrypoints: bot polling (dev), set_webhook
        integrations/      # Telegram Bot API клиент
    migrations/            # Alembic
    docker/                # entrypoint.sh (авто-миграции при старте)
    nginx/                 # reverse proxy + rate limiting
    monitoring/            # Prometheus/Alertmanager
    tests/                 # pytest
docker-compose.yml
Dockerfile
requirements.txt
```

## Быстрый старт (разработка)

```bash
cp .env.example .env
# заполните TELEGRAM_BOT_TOKEN и остальные секреты

docker compose up --build
```

Сервисы:
- API: `http://localhost/api/v1` (через Nginx)
- Swagger (только при `DEBUG=true`): `http://localhost:8000/docs`
- Grafana: `http://localhost:3000` (admin / значение `GRAFANA_ADMIN_PASSWORD`)
- Prometheus: `http://localhost:9090`

Для локальной разработки бота используется long polling
(`app/workers/bot_polling.py`). Для продакшена — webhook: выставите
`TELEGRAM_WEBHOOK_URL` и выполните:

```bash
docker compose exec bot python -m app.workers.set_webhook set
```

## Миграции

```bash
docker compose exec api alembic revision --autogenerate -m "описание"
docker compose exec api alembic upgrade head
```

(Миграции также применяются автоматически при старте контейнеров через
`docker/entrypoint.sh`.)

## Тесты

```bash
pip install -r requirements.txt
pip install pytest pytest-asyncio
pytest
```

## Процесс покупки (как реализовано)

1. Пользователь выбирает количество Stars в боте → `OrderService.create_order`
   создаёт заказ идемпотентно (Redis-блокировка по `telegram_id` + сумме).
2. `OrderService.create_invoice_link` создаёт Telegram-инвойс в `XTR`.
3. Telegram присылает `pre_checkout_query` → бот отвечает `answerPreCheckoutQuery`.
4. После оплаты приходит `successful_payment` (через бот-хендлер и/или
   webhook) → `PaymentService.process_successful_payment` фиксирует оплату
   идемпотентно (блокировка по `charge_id`) и переводит заказ в `PAID`.
5. В очередь `stars` Celery отправляется `task_send_stars_for_order` →
   `StarsService.send_stars` (идемпотентно, с ретраями и экспоненциальной
   задержкой) вызывает `deliver_stars` — точку интеграции, описанную выше.
6. `NotificationService` уведомляет пользователя на каждом значимом этапе.
7. Каждый переход статуса пишется в `order_events` для аудита.

## Идемпотентность и отказоустойчивость

- Все финансовые операции защищены распределёнными блокировками Redis
  (`app/core/redis.py: distributed_lock`) с TTL и безопасным снятием
  через Lua-скрипт (снимает только владелец).
- Webhook Telegram дедуплицируется по `update_id`
  (`is_duplicate_webhook`).
- Celery: `task_acks_late=True`, `task_reject_on_worker_lost=True`,
  экспоненциальный backoff при ретраях начисления Stars.
- Просроченные неоплаченные заказы переводятся в `EXPIRED` периодической
  задачей Celery Beat каждые 5 минут.

## Безопасность

- JWT (access/refresh) + RBAC-роли админов (`superadmin/finance/support/viewer`).
- Пароли — `argon2`.
- Webhook защищён секретным токеном `X-Telegram-Bot-Api-Secret-Token`.
- Rate limiting на уровне Nginx и Telegram-бота (Redis-based throttling).
