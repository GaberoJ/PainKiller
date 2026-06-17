# Roguelik Painkiller с LLM-агентом

Roguelike-игра с 2D-графикой, где врагами управляет LLM через MCP-протокол.  
Агент принимает решения на основе текущего состояния игры, используя набор инструментов (tools).

## Архитектура

```mermaid
C4Context
  title Архитектура Painkiller: Pain Domain

  Person(user, "Игрок / Пользователь", "Управляет игрой через Pygame UI или наблюдает за LLM-агентом")

  System_Boundary(backend, "Бэкенд-сервисы") {
    Container(ui, "Pygame UI", "Pygame Desktop Client", "Отрисовка, ввод, катсцены, эффекты")
    Container(game_service, "Game Service", "FastAPI + Game Logic", "Состояние, боевка, генерация, AI мобов")
    Container(mcp_server, "MCP Server", "FastAPI + JSON-RPC", "Мост между Agent и Game Service")
    Container(agent_runner, "Agent Runner", "FastAPI + LLM Client", "AgentLoop, LLM-мобы, логирование")
  }

  System_Ext(llm_providers, "LLM Провайдеры", "OpenAI, GigaChat, Dummy")

  Rel(user, ui, "Играет руками", "Клавиатура/Мышь")
  Rel(ui, game_service, "HTTP REST API", "move, attack, use_skill, end_turn, get_state")
  Rel(game_service, agent_runner, "HTTP POST /mob-decide", "Запрос решения для LLM-мобов")
  Rel(agent_runner, mcp_server, "MCP JSON-RPC over SSE", "list_tools, call_tool")
  Rel(mcp_server, game_service, "HTTP REST API", "Проксирует вызовы инструментов")
  Rel(agent_runner, llm_providers, "HTTP API", "Запросы к OpenAI/GigaChat")

  UpdateElementStyle(user, $fontColor="black", $bgColor="#e3f2fd", $borderColor="#1e88e5")
  UpdateElementStyle(ui, $fontColor="white", $bgColor="#2e7d32", $borderColor="#1b5e20")
  UpdateElementStyle(game_service, $fontColor="white", $bgColor="#d32f2f", $borderColor="#b71c1c")
  UpdateElementStyle(mcp_server, $fontColor="white", $bgColor="#6a1b9a", $borderColor="#4a148c")
  UpdateElementStyle(agent_runner, $fontColor="white", $bgColor="#00838f", $borderColor="#006064")
  UpdateElementStyle(llm_providers, $fontColor="white", $bgColor="#bf360c", $borderColor="#bf360c")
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

[MCP Contract](docs/mcp_contract.md)
