# Roguelik Painkiller с LLM-агентом

Roguelike-игра с 2D-графикой, где врагами управляет LLM через MCP-протокол.  
Агент принимает решения на основе текущего состояния игры, используя набор инструментов (tools).

## Архитектура

```mermaid
graph LR
    agent-runner -->|MCP over SSE (tools/list, tools/call)| mcp-server
    mcp-server -->|HTTP (REST)| game-service
```

**Границы ответственности:**  
`game-service` реализует игровую логику (состояние, карта, бои) и ничего не знает об LLM;  
`mcp-server` реализует MCP-протокол, проксирует вызовы инструментов в HTTP-запросы к игре и не содержит LLM-логики;  
`agent-runner` управляет циклом агента (лимиты, retry, выбор LLM), но не знает внутреннего состояния игры – только через MCP-tools.

## Переменные окружения

Создайте файл `.env` на основе `.env.example`:

| Переменная | Описание | Пример |
|------------|----------|--------|
| `LLM_PROVIDER` | Провайдер LLM (`dummy`, `openai`, `yandexgpt` и др.) | `dummy` |
| `MAX_STEPS` | Лимит шагов агента | `20` |
| `MAX_TOKENS` | Лимит токенов на партию | `5000` |
| `MCP_SERVER_URL` | URL MCP-сервера (внутри Docker) | `http://mcp-server:5001` |
| `GAME_SERVICE_URL` | URL game-service (внутри Docker) | `http://game-service:8000` |
| `RETRY_ATTEMPTS` | Количество повторов при ошибке | `2` |
| `RETRY_BACKOFF` | Задержка между повторами (сек) | `1.0` |
| `SEED` | Сид для воспроизводимости | `42` |

## Как запустить

Выполните в терминале:

cp .env.example .env
docker compose up --build

Все три сервиса (`game-service`, `mcp-server`, `agent-runner`) поднимутся автоматически.  
Game-service доступен на `http://localhost:8000`, MCP-сервер — на `http://localhost:5001` (SSE).  
Agent-runner не публикует порты.

## Использование AI

На текущем этапе агент использует `LLM_PROVIDER=dummy` (случайные действия).  
Реальные провайдеры (OpenAI, YandexGPT и др.) будут добавлены позже.

## Состояние на чекпоинт (20.05)

- Три контейнера поднимаются одной командой `docker compose up --build`
- MCP-контракт содержит 5+ tools, описан в `docs/mcp-contract.md`
- Агент подключается к MCP-серверу через SSE, вызывает `tools/list` и `tools/call`
- Game-service возвращает заглушечные данные (in-memory state)

## Ссылка на MCP-контракт

[MCP Contract](docs/mcp-contract.md)