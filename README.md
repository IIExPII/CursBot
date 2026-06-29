# Telegram bot and currency rates API

Сервис получает курсы валют из публичного API kurs-rublya.ru и предоставляет их через Telegram-бота и HTTP API.

Важно: источник использует данные ЦБ РФ, но официальный курс не является биржевым realtime-потоком. Сервис обновляет локальный кэш с заданным интервалом.

## Возможности

- Telegram-команды `/rates`, `/all`, `/rate USD`, `/convert 100 USD RUB`, `/api`.
- HTTP API для клиентов с опциональными ключами доступа.
- Кэширование курсов через `CBR_CACHE_TTL_SECONDS`.
- Без сторонних Python-зависимостей.

## Быстрый запуск

1. Установите Python 3.11+.
2. Создайте `.env` по примеру `.env.example` или задайте переменные окружения.
3. Запустите сервис:

```powershell
python -m app.main
```

Для Telegram-бота нужен токен от BotFather:

```powershell
$env:TELEGRAM_BOT_TOKEN="123456:telegram-bot-token"
python -m app.main
```

Если `TELEGRAM_BOT_TOKEN` не задан, запустится только HTTP API.

## Переменные окружения

| Переменная | Назначение | Значение по умолчанию |
| --- | --- | --- |
| `TELEGRAM_BOT_TOKEN` | Токен Telegram-бота | не задан |
| `API_HOST` | Адрес HTTP API | `0.0.0.0` |
| `API_PORT` | Порт HTTP API | `8080` |
| `PORT` | Порт, который задает хостинг | используется, если `API_PORT` не задан |
| `API_KEYS` | Ключи клиентов через запятую | публичный доступ |
| `CBR_CACHE_TTL_SECONDS` | Время жизни кэша курсов | `300` |
| `TELEGRAM_POLL_TIMEOUT_SECONDS` | Timeout long polling Telegram | `30` |

## Деплой на Render

Проект подготовлен для Render Blueprint через `render.yaml`.

1. Загрузите проект в GitHub-репозиторий.
2. Откройте Render и выберите `New` -> `Blueprint`.
3. Подключите репозиторий с этим проектом.
4. Render найдет `render.yaml` и создаст web service.
5. В переменных окружения укажите:
   - `TELEGRAM_BOT_TOKEN` - токен от BotFather
   - `API_KEYS` - ключи клиентов через запятую, например `client-demo-key`
6. Нажмите `Apply` или `Deploy`.

Render передает порт через `PORT`, сервис автоматически его использует. После деплоя API будет доступен по адресу вида:

```text
https://tg-currency-rates-bot.onrender.com/health
```

Бесплатные тарифы хостингов могут иметь ограничения по времени работы, сну сервиса и лимитам ресурсов. Для гарантированной круглосуточной работы лучше использовать платный тариф или VPS.

## API

Если `API_KEYS` задан, передавайте ключ в заголовке:

```http
X-API-Key: client-demo-key
```

Или в query-параметре `api_key`.

### `GET /health`

Проверка работоспособности.

### `GET /api/v1/rates`

Возвращает все курсы.

```powershell
Invoke-RestMethod "http://localhost:8080/api/v1/rates" -Headers @{"X-API-Key"="client-demo-key"}
```

### `GET /api/v1/rates/USD`

Возвращает курс одной валюты.

```powershell
Invoke-RestMethod "http://localhost:8080/api/v1/rates/USD" -Headers @{"X-API-Key"="client-demo-key"}
```

### `GET /api/v1/convert?amount=100&from=USD&to=RUB`

Конвертация через официальный курс ЦБ.

```powershell
Invoke-RestMethod "http://localhost:8080/api/v1/convert?amount=100&from=USD&to=RUB" -Headers @{"X-API-Key"="client-demo-key"}
```

## Источник данных

Используется публичный API:

- `https://kurs-rublya.ru/api/v1/rates/latest/`
- документация: `https://kurs-rublya.ru/api-docs/`
