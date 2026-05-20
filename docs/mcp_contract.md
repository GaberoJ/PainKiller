# MCP Contract — Painkiller Roguelike

Версия: 1.0
Дата: 2026-05-20

## Список tools (5+)

MCP-сервер предоставляет следующие tools для agent-runner:

| # | Tool name | Описание |
|---|-----------|----------|
| 1 | `get_player_state` | Получить текущее состояние игрока (HP, позиция, инвентарь) |
| 2 | `move_player` | Переместить игрока в направлении (up/down/left/right) |
| 3 | `attack_mob` | Атаковать моба по ID |
| 4 | `pick_item` | Подобрать предмет по ID |
| 5 | `get_map` | Получить карту, мобов и предметы |

---

## 1. get_player_state

**Описание:** Возвращает текущее состояние игрока: HP, максимальное HP, позицию на карте, инвентарь.

**Аргументы:** нет

**JSON Schema:**
```json
{
  "type": "object",
  "properties": {},
  "required": []
}


**Пример запроса:**

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "tools/call",
  "params": {
    "name": "get_player_state",
    "arguments": {}
  }
}
```

**Пример ответа:**

```json
{
  "hp": 100,
  "max_hp": 100,
  "position": { "x": 0, "y": 0 },
  "inventory": [{ "id": 1, "name": "health_potion" }]
}
```

---

## 2. move_player

**Описание:** Переместить игрока

**Аргументы:** direction (up / down / left / right)

**Пример запроса:**

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/call",
  "params": {
    "name": "move_player",
    "arguments": {
      "direction": "up"
    }
  }
}
```

**Пример ответа (успех):**

```json
{
  "position": { "x": 0, "y": 1 },
  "message": "moved"
}
```

**Пример ошибки (невалидный direction):**

```json
{
  "error": "invalid direction"
}
```

---

## 3. attack_mob

**Описание:** Атаковать моба

**Аргументы:** mob_id (число)

**Пример запроса:**

```json
{
  "jsonrpc": "2.0",
  "id": 3,
  "method": "tools/call",
  "params": {
    "name": "attack_mob",
    "arguments": {
      "mob_id": 1
    }
  }
}
```

**Пример ответа (моб жив):**

```json
{
  "mob_id": 1,
  "damage": 10,
  "mob_hp": 20
}
```

**Пример ответа (моб умер):**

```json
{
  "mob_id": 1,
  "damage": 10,
  "mob_hp": 0,
  "message": "mob died"
}
```

**Пример ошибки (моб не найден):**

```json
{
  "error": "mob not found"
}
```

---

## 4. pick_item

**Описание:** Подобрать предмет

**Аргументы:** item_id (число)

**Пример запроса:**

```json
{
  "jsonrpc": "2.0",
  "id": 4,
  "method": "tools/call",
  "params": {
    "name": "pick_item",
    "arguments": {
      "item_id": 1
    }
  }
}
```

**Пример ответа:**

```json
{
  "inventory": [
    { "id": 1, "name": "health_potion" },
    { "id": 2, "name": "potion" }
  ]
}
```

**Пример ошибки (предмет не найден):**

```json
{
  "error": "item not found"
}
```

---

## 5. get_map

**Описание:** Получить карту с мобами и предметами

**Аргументы:** нет

**Пример запроса:**

```json
{
  "jsonrpc": "2.0",
  "id": 5,
  "method": "tools/call",
  "params": {
    "name": "get_map",
    "arguments": {}
  }
}
```

**Пример ответа:**

```json
{
  "width": 10,
  "height": 10,
  "rooms": [
    { "x": 0, "y": 0, "w": 4, "h": 4 }
  ],
  "mobs": [
    { "id": 1, "type": "goblin", "hp": 30, "pos": { "x": 5, "y": 5 } }
  ],
  "items": [
    { "id": 1, "name": "potion", "pos": { "x": 2, "y": 2 } }
  ]
}
```

---
