# Реализация архитектурных подсистем

## Выполнено ранее
- [x] redis.py: исправлен критический баг с aclose() на shared connection pool
- [x] redis.py: добавлены комментарии-предупреждения, что клиенты из пула нельзя закрывать
- [x] Исправить order_repository.py: list_admin() — selectinload не должен быть в count-запросе
- [x] Исправить order_repository.py: get_expired_orders() — добавить type hint для cutoff
- [x] Исправить models/payment.py: paid_at — str -> DateTime(timezone=True)
- [x] Создана миграция 0002 для изменения типа paid_at
- [x] Исправить tests/conftest.py: event_loop фикстура — задать политику
- [x] Проверить README.md на актуальность
- [x] Проверить requirements.txt
- [x] Добавить проверку статуса в create_invoice_link (нельзя повторно создать инвойс)
- [x] Создана UX-дизайн документация (docs/ux_design.md)
- [x] Создать VersionMixin в mixins.py
- [x] Исправить payment.py — Decimal, UNIQUE на telegram_charge_id, CheckConstraint, VersionMixin
- [x] Исправить order.py — Decimal, VersionMixin, CheckConstraint
- [x] Переписать payment_service.py — транзакции, SELECT FOR UPDATE, Decimal
- [x] Переписать order_service.py — Decimal, транзакции, SELECT FOR UPDATE
- [x] Создать миграцию 0003 с изменениями модели

## Новые архитектурные компоненты
### 1. Correlation ID
- [ ] **app/core/logging.py** — добавить contextvars для correlation_id и actor_id
- [ ] **app/api/middlewares/correlation.py** — FastAPI middleware
- [ ] **app/bot/middlewares/correlation.py** — aiogram middleware

### 2. Модели БД
- [ ] **app/models/audit_log.py** — AuditLog модель
- [ ] **app/models/outbox.py** — OutboxEvent модель
- [ ] **app/models/dlq.py** — DeadLetterQueue модель
- [ ] Обновить **app/models/__init__.py**

### 3. Audit Log — хуки и интеграция
- [ ] **app/repositories/audit_hooks.py** — SQLAlchemy before_flush лисенер
- [ ] Интегрировать в order_service.py / payment_service.py

### 4. Сервис Outbox
- [ ] **app/services/outbox_service.py** — запись событий outbox
- [ ] **app/tasks/base_task.py** — DLQAwareTask базовый класс Celery
- [ ] **app/tasks/outbox_worker.py** — Celery-воркер для разгребания outbox

### 5. Health endpoints
- [ ] **app/schemas/system.py** — pydantic схемы для health
- [ ] **app/api/v1/system.py** — эндпоинты /health/live и /health/ready

### 6. Миграция 0004
- [ ] Создать миграцию для новых таблиц: audit_logs, outbox_events, dead_letter_queue