import pygame

# Grid
CELL_SIZE = 32
GRID_WIDTH = 20
GRID_HEIGHT = 20

MAP_PIXEL_WIDTH = GRID_WIDTH * CELL_SIZE
MAP_PIXEL_HEIGHT = GRID_HEIGHT * CELL_SIZE

# Window
UI_PANEL_HEIGHT = 160  # bottom panel height (portrait + skills + inventory)
WINDOW_WIDTH = MAP_PIXEL_WIDTH
WINDOW_HEIGHT = MAP_PIXEL_HEIGHT + UI_PANEL_HEIGHT

# Colors
COLORS = {
    "bg": (10, 10, 10),
    "wall": (50, 50, 50),
    "floor": (30, 30, 30),
    "grid": (45, 45, 45),
    "player": (100, 200, 100),
    "mob": (200, 70, 70),
    "item": (200, 200, 50),
    "ui_bg": (18, 18, 18),
    "ui_border": (70, 70, 70),
    "text": (220, 220, 220),
    "health": (100, 200, 100),
    "fury": (200, 200, 50),
    "sin": (180, 80, 80),
}

# Fonts
FONT_SMALL = 14
FONT_NORMAL = 16
FONT_LARGE = 20

FPS = 60
