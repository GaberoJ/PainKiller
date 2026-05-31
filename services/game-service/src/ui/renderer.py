import pygame
from .constants import *


class Renderer:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
        pygame.display.set_caption("Painkiller: Battle UI")
        self.clock = pygame.time.Clock()

        self.font_small = pygame.font.Font(None, FONT_SMALL)
        self.font = pygame.font.Font(None, FONT_NORMAL)
        self.font_large = pygame.font.Font(None, FONT_LARGE)

    def render(self, state: dict):
        self.screen.fill(COLORS["bg"])
        self.draw_map(state.get("map", {}))
        self.draw_items(state.get("items", []))
        self.draw_mobs(state.get("mobs", []))
        self.draw_player(state.get("player", {}))
        self.draw_bottom_ui(state.get("player", {}))

        pygame.display.flip()
        self.clock.tick(FPS)

    def draw_map(self, map_data: dict):
        width = map_data.get("width", GRID_WIDTH)
        height = map_data.get("height", GRID_HEIGHT)
        walls = map_data.get("walls") or [[False]*width for _ in range(height)]

        for y in range(height):
            for x in range(width):
                rect = pygame.Rect(x*CELL_SIZE, y*CELL_SIZE, CELL_SIZE, CELL_SIZE)
                color = COLORS["wall"] if walls[y][x] else COLORS["floor"]
                pygame.draw.rect(self.screen, color, rect)
                pygame.draw.rect(self.screen, COLORS["grid"], rect, 1)

    def draw_player(self, player_data: dict):
        pos = player_data.get("position", [0,0])
        x, y = pos[0], pos[1]
        rect = pygame.Rect(x*CELL_SIZE, y*CELL_SIZE, CELL_SIZE, CELL_SIZE)
        pygame.draw.rect(self.screen, COLORS["player"], rect)
        pygame.draw.rect(self.screen, (50,150,50), rect, 2)

    def draw_mobs(self, mobs: list):
        for mob in mobs:
            pos = mob.get("position", [0,0])
            x, y = pos[0], pos[1]
            rect = pygame.Rect(x*CELL_SIZE+4, y*CELL_SIZE+4, CELL_SIZE-8, CELL_SIZE-8)
            pygame.draw.rect(self.screen, COLORS["mob"], rect)
            # HP
            hp_text = f"{mob.get('hp',0)}/{mob.get('max_hp',0)}"
            surf = self.font_small.render(hp_text, True, COLORS["text"])
            self.screen.blit(surf, (x*CELL_SIZE, y*CELL_SIZE + CELL_SIZE - 12))

    def draw_items(self, items: list):
        for item in items:
            pos = item.get("position", [0,0])
            x, y = pos[0], pos[1]
            rect = pygame.Rect(x*CELL_SIZE+10, y*CELL_SIZE+10, CELL_SIZE-20, CELL_SIZE-20)
            pygame.draw.rect(self.screen, COLORS["item"], rect)

    def draw_bottom_ui(self, player: dict):
        panel_rect = pygame.Rect(0, MAP_PIXEL_HEIGHT, WINDOW_WIDTH, UI_PANEL_HEIGHT)
        pygame.draw.rect(self.screen, COLORS["ui_bg"], panel_rect)
        pygame.draw.line(self.screen, COLORS["ui_border"], (0, MAP_PIXEL_HEIGHT), (WINDOW_WIDTH, MAP_PIXEL_HEIGHT), 2)

        # Portrait area (left)
        px = 10
        py = MAP_PIXEL_HEIGHT + 10
        portrait_rect = pygame.Rect(px, py, 120, 120)
        pygame.draw.rect(self.screen, (40,40,40), portrait_rect)
        pygame.draw.rect(self.screen, (80,80,80), portrait_rect, 2)

        # Player stats near portrait
        sx = px + 140
        sy = py
        self._draw_stat_line(sx, sy, "HP", f"{player.get('hp',0)}/{player.get('max_hp',0)}", COLORS['health'])
        sy += 22
        self._draw_stat_line(sx, sy, "Fury", f"{player.get('fury',0)}/{player.get('max_fury',0)}", COLORS['fury'])
        sy += 22
        self._draw_stat_line(sx, sy, "Sin", f"{player.get('sin',0)}", COLORS['sin'])

        # Skills slots (center)
        skills = player.get('skills', [])
        slots_x = WINDOW_WIDTH//2 - (4*60)//2
        slots_y = MAP_PIXEL_HEIGHT + 20
        for i in range(4):
            slot_rect = pygame.Rect(slots_x + i*60, slots_y, 52, 52)
            pygame.draw.rect(self.screen, (30,30,30), slot_rect)
            pygame.draw.rect(self.screen, (80,80,80), slot_rect, 2)
            if i < len(skills):
                name = skills[i].get('name','')
                cost = skills[i].get('fury_cost',0)
                t = self.font_small.render(name[:10], True, COLORS['text'])
                self.screen.blit(t, (slot_rect.x+4, slot_rect.y+4))
                c = self.font_small.render(f"{cost}f", True, COLORS['fury'])
                self.screen.blit(c, (slot_rect.x+4, slot_rect.y+30))
            else:
                t = self.font_small.render("(empty)", True, (120,120,120))
                self.screen.blit(t, (slot_rect.x+4, slot_rect.y+18))

        # Inventory (right side of panel)
        inv_x = WINDOW_WIDTH - 200
        inv_y = MAP_PIXEL_HEIGHT + 10
        inv_label = self.font.render("Inventory", True, COLORS['text'])
        self.screen.blit(inv_label, (inv_x, inv_y))
        y = inv_y + 24
        for item in player.get('inventory', [])[:6]:
            it_surf = self.font_small.render(f"- {item.get('name')}", True, COLORS['text'])
            self.screen.blit(it_surf, (inv_x, y))
            y += 18

    def _draw_stat_line(self, x, y, label, value, color):
        lab = self.font_small.render(f"{label}:", True, COLORS['text'])
        val = self.font_small.render(value, True, color)
        self.screen.blit(lab, (x, y))
        self.screen.blit(val, (x+80, y))
