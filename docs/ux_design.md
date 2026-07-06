# UX-дизайн Telegram-бота продажи Stars

## Основной принцип: 3 клика до заказа

```
Открыть бот → Выбрать Stars → Оплатить
```

Максимум 3 экрана. Никаких лишних шагов.

---

## 1. Онбординг (первое открытие)

### Скриншот /start
```
🤖 Привет! Я — StarsBot

Покупай Telegram Stars и отправляй их друзьям 
в несколько нажатий.

🔥 50 Stars — от 50 ₽
🔥 500 Stars — от 500 ₽
🔥 5000 Stars — от 5 000 ₽

[ 💫 Купить Stars ]
[ 📖 Как это работает ]
[ 🇷🇺 Сменить язык ]
```

**Кнопка "Как это работает"** → короткое модальное окно (Inline-сообщение):

```
1. Выбираешь количество Stars
2. Оплачивашь через Telegram
3. Stars приходят мгновенно

Безопасно. Всё внутри Telegram.
```

**Кнопка "Сменить язык"** → выбор языка (ru/en/uk).

---

## 2. Главное меню (всегда)

```python
main_keyboard = [
    [KeyboardButton("💫 Купить Stars")],
    [KeyboardButton("📦 Мои заказы")],
    [KeyboardButton("❓ Помощь")],
]
```

После первого заказа добавляется:
```
    [KeyboardButton("⭐ Купить ещё")]
```

---

## 3. Выбор количества Stars (Экран 1)

После нажатия "💫 Купить Stars":

```
🎯 Сколько Stars покупаем?

  50 — 50 ₽        🔥
  100 — 100 ₽    
  500 — 500 ₽     ⭐ ПОПУЛЯРНОЕ
  1 000 — 1 000 ₽
  5 000 — 5 000 ₽ 💎
  Своя сумма
```

Кнопки расположены как сетка 2×3 (InlineKeyboard).

**"Своя сумма":** 
```
Введи число от 50 до 1 000 000:

[_____500_____]

[ ✅ Подтвердить ]  [ ❌ Отмена ]
```

---

## 4. Подтверждение (Экран 2)

```
📋 Проверь заказ:

Stars:    500 ⭐
Цена:    500 ₽
Способ:  Telegram Stars (XTR)

[ ✅ Перейти к оплате ]
[ 🔙 Назад к выбору ]
```

**Важно:** кнопка "Назад" возвращает к выбору количества без потери данных.

---

## 5. Оплата (Экран 3 — WebApp)

При нажатии "Перейти к оплате" открывается WebApp:

```html
<!-- WebApp: loading.html -->
<div class="loading">
  <img src="stars-animation.gif" />
  <p>Создаём инвойс...</p>
</div>

<!-- WebApp: payment.html -->
<div class="payment">
  <div class="star-counter">
    <span class="stars-count">500</span>
    <span class="stars-icon">⭐</span>
  </div>
  <div class="progress-bar">
    <div class="progress-fill"></div>
  </div>
  <div class="status-text">
    Ожидаем оплату...
  </div>
  <button class="pay-button" onclick="Telegram.WebApp.openInvoice(url)">
    💳 Оплатить 500 ₽
  </button>
</div>

<!-- После оплаты: success.html -->
<div class="success">
  <div class="checkmark">✅</div>
  <h2>Оплачено!</h2>
  <p>500 Stars уже начисляются...</p>
  <div class="stars-rain"><!-- CSS анимация падающих звёзд --></div>
  <button onclick="Telegram.WebApp.close()">
    ✅ Готово
  </button>
</div>
```

**Анимации WebApp:**
1. **Loading:** пульсирующая звезда с градиентом
2. **Payment:** progress-bar, который анимированно заполняется за 15 секунд (стандартный TTL инвойса)
3. **Success:** звёздный дождь CSS (confetti effect), кнопка "Готово"

---

## 6. Уведомления в чате

### Оплата прошла
```
✅ Оплата подтверждена!

500 Stars успешно зачислены 
на твой счёт.

✨ Баланс: 1 234 Stars

[ ⭐ Купить ещё ]  [ 📦 Заказы ]
```

### Ошибка оплаты
```
❌ Что-то пошло не так

Платёж не прошёл. Попробуй ещё раз 
или напиши в поддержку.

[ 🔄 Попробовать снова ]  [ 📞 Поддержка ]
```

### Истекло время оплаты
```
⏰ Время вышло

Ты не оплатил заказ вовремя.
Никаких списаний не было.

[ 🔄 Создать новый заказ ]
```

### Возврат
```
💳 Возврат выполнен

Средства вернутся на твой счёт 
в Telegram в ближайшее время.

Сумма: 500 ₽
Причина: по запросу

[ ⭐ Купить ещё ]
```

---

## 7. История заказов

```
📦 Мои заказы

┌─────────────────────────────┐
│ ✅ 500 Stars   —   500 ₽    │
│   21.03.2026, 14:30         │
│                           ›  │
├─────────────────────────────┤
│ ❌ 100 Stars   —   100 ₽    │
│   20.03.2026, 10:15         │
│   Ошибка оплаты           ›  │
├─────────────────────────────┤
│ 💫 1 000 Stars — 1 000 ₽   │
│   19.03.2026, 08:00         │
│   Выполняется             ›  │
└─────────────────────────────┘

Страница 1 из 3   [ ➡️ ]
```

При нажатии на заказ:
```
ℹ️ Заказ #12345

500 Stars  · 500 ₽
Статус: ✅ Завершён
Создан: 21.03.2026, 14:30
Оплачен: 21.03.2026, 14:31

[ ❓ Нашли ошибку? Написать в поддержку ]
```

---

## 8. Обработка ошибок

### Бот недоступен
```
⏳ Сервис временно недоступен

Мы уже работаем над этим.
Попробуй через несколько минут.

[ 🔄 Попробовать снова ]
```

### Пользователь заблокирован
```
🚫 Доступ ограничен

Обратись в поддержку для выяснения причин.

[ 📞 Поддержка ]
```

### Слишком много запросов
```
⏳ Слишком много запросов

Подожди немного перед следующим заказом.

⏱ Осталось: 30 секунд
```

### Ошибка валидации (своя сумма)
```
❌ Некорректная сумма

Минимум: 50 Stars
Максимум: 1 000 000 Stars

Введи число от 50 до 1 000 000.
```

---

## 9. Состояния загрузки

### Создание заказа
```
🔄 Создаём заказ...
⏳ Пожалуйста, подожди
```

### Ожидание оплаты
```
💳 Ожидаем оплату...

Ссылка отправлена.
Нажми «Оплатить» в сообщении выше.

⏱ Инвойс действителен: 14:59
```

**С timer:** обновлять сообщение раз в 30 секунд с обратным отсчётом.

---

## 10. Админ-панель (бот для администраторов)

```
🛠 Панель администратора

📊 Статистика
  ├ Сегодня: 12 заказов, 6 000 ₽
  ├ Неделя: 89 заказов, 44 500 ₽
  └ Месяц: 342 заказа, 171 000 ₽

👥 Пользователи
  └ Всего: 1 234

[ 🔍 Поиск заказа ]
[ 📋 Последние заказы ]
[ 🔄 Ретри упавших операций ]
[ 📞 Поддержка (N новых) ]
```

---

## 11. Навигационная карта (Flow)

```
[ /start ]
   │
   ├── [💫 Купить Stars]
   │      │
   │      ├── [Выбор количества]
   │      │      │
   │      │      ├── [50/100/500/1000/5000]
   │      │      └── [Своя сумма]
   │      │             │
   │      │      ┌──────┘
   │      │      ↓
   │      ├── [Подтверждение]
   │      │      │
   │      │      ├── ✅ [Оплатить → WebApp]
   │      │      └── 🔙 [Назад к выбору]
   │      │
   │      └── [Результат]
   │             ├── ✅ Успех → Уведомление
   │             ├── ❌ Ошибка → Повторить
   │             └── ⏰ Истекло → Новый заказ
   │
   ├── [📦 Мои заказы]
   │      │
   │      └── [Список → Детали заказа]
   │
   ├── [❓ Помощь]
   │      │
   │      └── [FAQ / Поддержка]
   │
   ├── [⭐ Купить ещё] (после первого заказа)
   │
   └── [🇷🇺 Сменить язык]
          │
          └── [RU / EN / UK]
```

---

## 12. WebApp: анимации и UI

### Анимация загрузки (CSS)
```css
@keyframes pulse {
  0% { transform: scale(1); opacity: 1; }
  50% { transform: scale(1.2); opacity: 0.7; }
  100% { transform: scale(1); opacity: 1; }
}

@keyframes confetti {
  0% { transform: translateY(-100vh) rotate(0deg); }
  100% { transform: translateY(100vh) rotate(720deg); }
}

@keyframes progress {
  from { width: 0%; }
  to { width: 100%; }
}
```

### Цветовая схема
- Primary: `#246FF2` (Telegram Blue)
- Success: `#31B545` (зелёный)
- Error: `#E53935` (красный)
- Background: `#f0f0f0` (светлая тема)

### Минимализм
- WebApp содержит только: логотип, сумму, progress-bar, кнопку
- Никаких меню, навигации, лишнего текста
- Фокус на действии "Оплатить"

---

## 13. Метрики UX

| Метрика | Цель | Как измерять |
|---------|------|-------------|
| Time-to-order | < 30 сек | От /start до нажатия "Оплатить" |
| Conversion | > 60% | Создан → оплачен |
| Drop-off на шаге 1 | < 20% | Выбрал сумму → подтвердил |
| Drop-off на шаге 2 | < 10% | Подтвердил → оплатил |
| Повторные заказы | > 40% | Доля пользователей с >1 заказом |
| NPS | > 50 | Опрос после 3-го заказа |

---

## 14. Клавиатуры (Python-код)

```python
from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)
from aiogram.utils.keyboard import InlineKeyboardBuilder


def get_main_menu(is_returning: bool = False) -> ReplyKeyboardMarkup:
    """Главное меню."""
    buttons = [
        [KeyboardButton(text="💫 Купить Stars")],
    ]
    if is_returning:
        buttons.insert(0, [KeyboardButton(text="⭐ Купить ещё")])
    buttons.extend([
        [KeyboardButton(text="📦 Мои заказы")],
        [KeyboardButton(text="❓ Помощь")],
    ])
    return ReplyKeyboardMarkup(
        keyboard=buttons,
        resize_keyboard=True,
    )


def get_stars_amount_keyboard() -> InlineKeyboardMarkup:
    """Выбор количества Stars (сетка 2×3)."""
    builder = InlineKeyboardBuilder()
    amounts = [
        ("50 ⭐", "50"),
        ("100 ⭐", "100"),
        ("500 ⭐ 🔥", "500"),
        ("1 000 ⭐", "1000"),
        ("5 000 ⭐ 💎", "5000"),
        ("✏️ Своя", "custom"),
    ]
    for label, value in amounts:
        builder.button(text=label, callback_data=f"stars:{value}")
    builder.adjust(2)
    return builder.as_markup()


def get_confirmation_keyboard(stars: int) -> InlineKeyboardMarkup:
    """Экран подтверждения."""
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Перейти к оплате", callback_data=f"pay:{stars}")
    builder.button(text="🔙 Назад", callback_data="back_to_amount")
    builder.adjust(1)
    return builder.as_markup()


def get_after_payment_keyboard() -> InlineKeyboardMarkup:
    """После успешной оплаты."""
    builder = InlineKeyboardBuilder()
    builder.button(text="⭐ Купить ещё", callback_data="buy_more")
    builder.button(text="📦 Мои заказы", callback_data="my_orders")
    builder.adjust(1)
    return builder.as_markup()


def get_error_keyboard(retry_payload: str | None = None) -> InlineKeyboardMarkup:
    """При ошибке оплаты."""
    builder = InlineKeyboardBuilder()
    if retry_payload:
        builder.button(text="🔄 Попробовать снова", callback_data=f"retry:{retry_payload}")
    builder.button(text="📞 Поддержка", callback_data="support")
    builder.adjust(1)
    return builder.as_markup()