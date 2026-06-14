# Grid and cell sizes (increased for desktop play)
# Reduce default cell size to fit smaller displays and lower window width
# Fit a 1080px width: map + panel should not exceed 1080
# Keep GRID_WIDTH=20 and compute cell to fit: choose CELL_SIZE=40 -> MAP=800
CELL_SIZE = 72
GRID_WIDTH = 12
GRID_HEIGHT = 12
MAP_PIXEL_WIDTH = GRID_WIDTH * CELL_SIZE
MAP_PIXEL_HEIGHT = GRID_HEIGHT * CELL_SIZE
SPRITE_SIZE = 108

# Narrow panel to fit 1080 total width
PANEL_WIDTH = 280
WINDOW_WIDTH = MAP_PIXEL_WIDTH + PANEL_WIDTH
WINDOW_HEIGHT = max(MAP_PIXEL_HEIGHT, 800)

UI_PADDING = 16

# Colors
COLORS = {
    "bg": (12, 12, 16),
    "floor": (45, 45, 60),#(30, 30, 40)
    "wall": (30, 30, 40), #(45, 45, 60)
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
    "sin": (170, 70, 170),
    "slot_empty": (45, 45, 55),
}

# Fonts
FONT_SIZE_SMALL = 13
FONT_SIZE_NORMAL = 14
FONT_SIZE_LARGE = 20

# FPS
FPS = 60

# Skill slot layout
SKILL_SLOT_SIZE = 56
SKILL_GAP = 10

# Inventory layout
INVENTORY_SLOT_SIZE = 40
INVENTORY_GAP = 8

# Portrait area
PORTRAIT_SIZE = 72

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