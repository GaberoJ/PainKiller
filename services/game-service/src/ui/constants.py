# Grid and cell sizes (increased for desktop play)
# Reduce default cell size to fit smaller displays and lower window width
# Fit a 1080px width: map + panel should not exceed 1080
# Keep GRID_WIDTH=20 and compute cell to fit: choose CELL_SIZE=40 -> MAP=800
CELL_SIZE = 80
GRID_WIDTH = 13
GRID_HEIGHT = 13
MAP_PIXEL_WIDTH = GRID_WIDTH * CELL_SIZE
MAP_PIXEL_HEIGHT = GRID_HEIGHT * CELL_SIZE
SPRITE_SIZE = 108

# Narrow panel to fit 1080 total width
PANEL_WIDTH = 480          # увеличено
WINDOW_WIDTH = MAP_PIXEL_WIDTH + PANEL_WIDTH
WINDOW_HEIGHT = max(MAP_PIXEL_HEIGHT, 800)

UI_PADDING = 16

# Colors (без изменений)
COLORS = {
    "bg": (12, 12, 16),
    "floor": (45, 45, 60),
    "wall": (30, 30, 40),
    "grid": (55, 55, 75),
    "player": (100, 200, 120),
    "mob": (215, 70, 70),
    "item": (225, 210, 95),
    "panel_bg": (18, 18, 28),
    "panel_border": (70, 70, 90),
    "text": (240, 240, 255),
    "accent": (125, 185, 255),
    "health": (220, 90, 100),
    "fury": (220, 190, 85),
    "sin": (182, 40, 230),
    "slot_empty": (45, 45, 55),
    "souls": (230, 150, 40),
}

# Fonts (увеличены)
FONT_SIZE_SMALL = 20
FONT_SIZE_NORMAL = 28
FONT_SIZE_LARGE = 36

# FPS
FPS = 30

# Skill slot layout (для совместимости оставлены, но используются по-новому)
SKILL_SLOT_SIZE = 100
SKILL_GAP = 15

# Inventory layout
INVENTORY_SLOT_SIZE = 50
INVENTORY_GAP = 12

# Portrait area (увеличено)
PORTRAIT_SIZE = 140
PORTRAIT_ICON_SIZE = 132

# Networking defaults
GAME_SERVICE_URL = "http://localhost:8000"

# Asset placeholders for future sprite support
DEFAULT_SPRITES = {
    "player": None,
    "gnarl_hound": None,
    "chain_spirit": None,
    "bone_archer": None,
    "doubter": None,
    "harvester": None,
}

# Смещение для статов (после портрета)
PANEL_STATS_X_OFFSET = PORTRAIT_SIZE + UI_PADDING

# Смещение по Y от верха панели до заголовка "Skills" и "Inventory"
PANEL_SKILLS_START_Y = 160
PANEL_INVENTORY_START_Y = 550

# Параметры строки со статами (HP, Fury)
STAT_ROW_HEIGHT = 40          # высота одной строки статов
STAT_BAR_HEIGHT = 14          # высота полоски
STAT_BAR_WIDTH = 200          # ширина полоски

# Параметры блока скиллов
SKILL_SLOT_HEIGHT = 80        # высота одного слота скилла
SKILL_SLOT_GAP = 10           # отступ между слотами
SKILL_ICON_SIZE = 80          # размер иконки скилла
SKILL_NAME_OFFSET_X = 90      # отступ для названия от левого края слота
SKILL_DESC_OFFSET_Y = 36      # отступ для описания по Y
SKILL_COST_OFFSET_Y = 58      # отступ для цены/кулдауна по Y
SKILL_DESCR_LENGTH = 50         # максимальная длина описания скилла

# Параметры блока инвентаря
INVENTORY_SLOT_HEIGHT = 46    # высота одного слота инвентаря
INVENTORY_SLOT_GAP = 6        # отступ между слотами
INVENTORY_ICON_SIZE = 32      # размер иконки предмета

# Параметры сообщения (внизу панели)
MESSAGE_BOX_HEIGHT = 40       # высота строки сообщения
MESSAGE_BOTTOM_OFFSET = 50    # отступ от низа окна до сообщения

# Параметры тултипа (всплывающая подсказка)
TOOLTIP_PADDING = 8           # отступ внутри тултипа

# Имя файла портрета
PORTRAIT_FILENAME = "portrait.png"

# Имя файла сундука
CHEST_FILENAME = "chest.png"

# Параметры анимации эффектов (decal)
EFFECT_DURATION = 2000          # длительность эффекта в миллисекундах
EFFECT_START_SCALE = 0.1       # начальный масштаб
EFFECT_MAX_SCALE = 1.0         # максимальный масштаб
DECAL_FILENAME = "decal.png"   # имя файла со спрайтом эффекта