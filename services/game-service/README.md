Запуск и добавление спрайтов для Game Service (UI)

Требования
- Python 3.10+ (в проекте использовался 3.14)
- Рекомендуемый pygame: pygame-ce==2.5.7

Установка (Windows, PowerShell)
```powershell
cd "D:\mse\software design\Painkiller"
python -m venv .venv
.\.venv\Scripts\Activate
pip install -r services/game-service/requirements.txt
```

Запуск
- Запустить backend (FastAPI):
```powershell
.\.venv\Scripts\python.exe services/game-service/src/main.py
```
- Запустить UI (Pygame клиент):
```powershell
.\.venv\Scripts\python.exe services/game-service/src/ui/game_loop.py
```

Добавление спрайтов
- Папка для ассетов: `services/game-service/src/ui/assets/`
- Имена файлов: `key.png` — ключи определяются в `constants.py` (словарь `DEFAULT_SPRITES`) и по `type` мобов/ предметов из бэкенда.
  - Примеры ключей: `player.png`, `gnarl_hound.png`, `bone_archer.png`, `item.png` и т.д.
- Рекомендуемые размеры:
  - Карта (текстуры тайлов / сущности на поле): примерно `48x48` или `64x64` (подстраиваются под `CELL_SIZE` в `constants.py`).
  - Портрет игрока: около `88x88` (значение `PORTRAIT_SIZE`).
  - Инвентарь: около `48x48` (значение `INVENTORY_SLOT_SIZE`).
- Фоллбек: если спрайт отсутствует, UI автоматически отрисует цветной прямоугольник с обводкой.

Поведение UI
- Лог действий/уведомлений отображается в правой панели (последние записи).
- Недоступные скиллы затемняются и показывают оставшуюся перезарядку.
- После выполнения действия клиент сразу опрашивает `/state` для уменьшения задержки.
- Последовательный показ ходов врагов: если бэкенд возвращает изменившиеся позиции мобов, UI проигрывает их по очереди (анимация движения). Для информативного лога у мобов полезно, чтобы у них были `id` и `name`.

Советы по отладке производительности
- Частое опрашивание увеличивает нагрузку на бэкенд; при необходимости уменьшите `start_auto_refresh()` интервал в `services/game-service/src/ui/game_loop.py`.
- Если появляется ошибка импорта pygame или конфликт SDL, установите рекомендованную версию `pygame-ce` и проверьте, что в PATH нет конфликтующих `SDL2.dll`.

Изменяемые параметры UI
- `services/game-service/src/ui/constants.py` — всё, что связано с размерами (`CELL_SIZE`, `PANEL_WIDTH`, `PORTRAIT_SIZE`, размеры слотов и т.д.).
