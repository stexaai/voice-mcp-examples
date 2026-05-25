# Stexa Voice MCP — Примеры подключения

[![Status](https://img.shields.io/badge/Status-Stable-green)](https://stexa.ru/mcp/v1/health)
[![Protocol](https://img.shields.io/badge/MCP-2024--11--05-blue)](https://spec.modelcontextprotocol.io)
[![Auth](https://img.shields.io/badge/Auth-OAuth%202.1-orange)](https://stexa.ru/.well-known/oauth-authorization-server)

**Голосовая телефония как MCP-инструмент.** Дайте вашему AI-агенту возможность совершать реальные исходящие звонки, получать расшифровки диалогов и отслеживать статус вызовов — всё через Model Context Protocol.

```
stexa_call_outbound("+79991234567")  →  AI-бот дозванивается, говорит, записывает
stexa_get_transcript("oc:42")        →  [{"role": "bot", "text": "..."}, ...]
```

→ [Документация](https://stexa.ru/voice-mcp) · [Получить ключ](https://stexa.ru/cabinet/mcp-server) · [Live демо](https://stexa.ru/demo)

---

## Что в этом репозитории

| Путь | Описание |
|------|----------|
| [`examples/claude-desktop/`](examples/claude-desktop/) | Конфиг для Claude Desktop |
| [`examples/cursor/`](examples/cursor/) | Настройки `.cursor/mcp.json` для Cursor |
| [`examples/python/`](examples/python/) | Прямые HTTP-вызовы через Python + httpx |
| [`examples/n8n/`](examples/n8n/) | Workflow для n8n (импорт одним файлом) |

---

## Быстрый старт (5 минут)

### Шаг 1 — Получить API-ключ

1. Зарегистрируйтесь на [stexa.ru](https://stexa.ru)
2. Откройте **Кабинет → MCP-сервер → + Создать ключ**
3. Скопируйте ключ (формат `stx_live_...`)

> Также поддерживается **OAuth 2.1** — рекомендуется для production-интеграций. См. [раздел OAuth](#настройка-oauth-21) ниже.

---

### Шаг 2 — Подключить MCP-клиент

#### Claude Desktop

Добавьте в конфиг-файл:
- macOS: `~/Library/Application Support/Claude/claude_desktop_config.json`
- Windows: `%APPDATA%\Claude\claude_desktop_config.json`

```json
{
  "mcpServers": {
    "stexa-voice": {
      "url": "https://stexa.ru/mcp/v1/jsonrpc",
      "headers": {
        "Authorization": "Bearer stx_live_ВАШ_КЛЮЧ"
      }
    }
  }
}
```

Перезапустите Claude Desktop — инструменты Stexa появятся в списке автоматически.

Вариант с OAuth (без статичного ключа):
```json
{
  "mcpServers": {
    "stexa-voice": {
      "url": "https://stexa.ru/mcp/v1/jsonrpc",
      "auth": "oauth2"
    }
  }
}
```

При первом использовании Claude Desktop откроет браузер для авторизации.

---

#### Cursor

Создайте или отредактируйте `.cursor/mcp.json` в корне проекта (или `~/.cursor/mcp.json` глобально):

```json
{
  "mcpServers": {
    "stexa-voice": {
      "url": "https://stexa.ru/mcp/v1/jsonrpc",
      "headers": {
        "Authorization": "Bearer stx_live_ВАШ_КЛЮЧ"
      }
    }
  }
}
```

---

#### Python

```bash
pip install httpx
```

```python
from examples.python.connect_and_call import StexaMCPClient

client = StexaMCPClient(api_key="stx_live_ВАШ_КЛЮЧ")

# Асинхронный вызов — возвращает call_id немедленно
result = client.call_outbound("+79991234567")
call_id = result["call_id"]  # "oc:42"

# Синхронный вызов — блокирует до 90с, возвращает transcript
result = client.call_outbound("+79991234567", wait=True)
print(result["transcript"])
```

Полный пример: [`examples/python/connect_and_call.py`](examples/python/connect_and_call.py)

---

#### n8n

1. Откройте ваш экземпляр n8n
2. Перейдите в **Workflows → Import from file**
3. Загрузите [`examples/n8n/stexa_voice_workflow.json`](examples/n8n/stexa_voice_workflow.json)
4. Укажите API-ключ в заголовках HTTP Request-ноды
5. Активируйте и проверьте через Webhook-триггер

---

## Справочник инструментов

### `stexa_call_outbound`

Совершить исходящий голосовой звонок. AI-бот (Алина) дозванивается по номеру и ведёт диалог.

**Требуемый scope:** `call:write`

| Аргумент | Тип | Обяз. | Описание |
|----------|-----|:-----:|----------|
| `phone` | string | ✅ | Номер в формате E.164 (`+79991234567`) |
| `scenario_id` | string | — | ID сценария (по умолчанию — дефолтный сценарий тенанта) |
| `vars` | object | — | Переменные для подстановки в скрипт `{{name}}`, `{{date}}` |
| `wait_for_completion` | boolean | — | Ждать до 90с и вернуть transcript (по умолчанию: `false`) |
| `max_duration_s` | integer | — | Максимальная длительность звонка 30–600с (по умолчанию: `300`) |

**Ответ (асинхронный режим):**
```json
{
  "call_id": "oc:42",
  "status": "queued",
  "estimated_start_in_s": 5
}
```

**Ответ (wait_for_completion=true):**
```json
{
  "call_id": "oc:42",
  "status": "completed",
  "duration_s": 87,
  "transcript": [
    {"role": "bot", "text": "Добрый день! Это Алина из Stexa. Вам удобно говорить?"},
    {"role": "client", "text": "Да, слушаю вас."}
  ],
  "summary": "Клиент подтвердил запись на вторник в 15:00."
}
```

---

### `stexa_get_call_status`

Проверить текущий статус звонка.

**Требуемый scope:** `call:read`

| Аргумент | Тип | Обяз. | Описание |
|----------|-----|:-----:|----------|
| `call_id` | string | ✅ | Из `stexa_call_outbound` (формат `oc:N`) |

**Жизненный цикл статуса:**
```
queued → ringing → talking → completed
                            → failed (no_answer / busy / error)
```

---

### `stexa_get_transcript`

Получить расшифровку диалога завершённого (или текущего) звонка.

**Требуемый scope:** `transcript:read`

| Аргумент | Тип | Обяз. | Описание |
|----------|-----|:-----:|----------|
| `call_id` | string | ✅ | Из `stexa_call_outbound` |
| `include_summary` | boolean | — | Включить AI-сгенерированное summary (по умолчанию: `true`) |

Если звонок ещё идёт — возвращает `status: "in_progress"` с `partial_transcript`.

---

### `stexa_list_recent_calls`

Список последних звонков с фильтрами. Удобен для контекста перед новым звонком («звонили ли этому клиенту раньше?»).

**Требуемый scope:** `call:read`

| Аргумент | Тип | Описание |
|----------|-----|----------|
| `phone` | string | Фильтр по номеру |
| `since` | string | ISO-8601 метка времени (по умолчанию: 7 дней назад) |
| `limit` | integer | Количество результатов 1–100 (по умолчанию: `20`) |
| `origin` | string | `all` / `mcp` / `manual` / `scheduled` |

---

## Настройка OAuth 2.1

Для production-интеграций где встраивать статичный API-ключ неприемлемо:

| Endpoint | URL |
|----------|-----|
| Метаданные сервера авторизации | `https://stexa.ru/.well-known/oauth-authorization-server` |
| Метаданные защищённого ресурса | `https://stexa.ru/.well-known/oauth-protected-resource` |
| Динамическая регистрация клиента | `https://stexa.ru/mcp/v1/oauth/register` |

**Поддерживаемые флоу:**
- Authorization Code + PKCE (RFC 7636) — для пользовательских приложений
- Dynamic Client Registration (RFC 7591) — для автоматической регистрации агентов

**Регистрация клиента:**
```bash
curl -X POST https://stexa.ru/mcp/v1/oauth/register \
  -H "Content-Type: application/json" \
  -d '{
    "client_name": "Мой AI-агент",
    "redirect_uris": ["https://my-agent.example.com/callback"],
    "scope": "call:write call:read transcript:read"
  }'
```

Возвращает `client_id` и `client_secret` для Authorization Code флоу.

---

## Scopes авторизации

| Scope | Даёт доступ к |
|-------|---------------|
| `call:write` | `stexa_call_outbound` |
| `call:read` | `stexa_get_call_status`, `stexa_list_recent_calls` |
| `transcript:read` | `stexa_get_transcript` |

API-ключи созданные в кабинете включают все три scope по умолчанию.

---

## Rate limits

| Уровень | Лимит |
|---------|-------|
| По IP (глобально) | 60 запросов / минута |
| По API-ключу (глобально) | 120 запросов / минута |
| `stexa_call_outbound` на ключ | 10 звонков / минута |

---

## Параметры сервера

```
Endpoint:         POST https://stexa.ru/mcp/v1/jsonrpc
Health:           GET  https://stexa.ru/mcp/v1/health
Версия протокола: 2024-11-05
Транспорт:        HTTP (JSON-RPC 2.0)
Discovery:        GET  https://stexa.ru/mcp/v1/jsonrpc (tools/list, без auth)
```

---

## Кейсы использования

- **AI-триггерный обзвон** — агент звонит при событии в CRM
- **Напоминания о записи** — Claude напоминает клиентам за 24ч до визита голосом
- **Сбор отзывов** — NPS-опрос голосом после оказания услуги
- **Расшифровки в CRM** — обогащение лидов реальными диалогами
- **Запись в салон / клинику / автосервис** — голосовой бот ведёт запись

---

## Ссылки

- [Документация (RU)](https://stexa.ru/voice-mcp)
- [Documentation (EN)](https://stexa.ru/en/voice-mcp)
- [Кабинет — создать ключ](https://stexa.ru/cabinet/mcp-server)
- [Live демо](https://stexa.ru/demo)
- [Поддержка](mailto:support@stexa.ru)

---

## Лицензия

Stexa Voice MCP — проприетарный облачный сервис ([условия использования](https://stexa.ru/policy/terms) · [политика конфиденциальности](https://stexa.ru/policy/privacy)).
Примеры кода в этом репозитории доступны под лицензией **MIT**.
