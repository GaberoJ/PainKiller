import os
from pathlib import Path
import pygame
from constants import *


class AssetManager:
    def __init__(self):
        self.root = Path(__file__).resolve().parent / "assets"
        self.sprites = {}
        self.load_sprites()

    def load_sprites(self):
        keys = list(DEFAULT_SPRITES.keys())
        for key in keys:
            f = self.root / f"{key}.png"
            if f.exists():
                try:
                    surf = pygame.image.load(str(f)).convert_alpha()
                    self.sprites[key] = surf
                except Exception:
                    self.sprites[key] = None
            else:
                t = self.root / f"{key}.txt"
                if t.exists():
                    try:
                        txt = t.read_text().strip()
                        if txt.lower().startswith("color:"):
                            parts = txt.split(":", 1)[1].strip().split(",")
                            r, g, b = [int(p.strip()) for p in parts[:3]]
                            surf = pygame.Surface((CELL_SIZE, CELL_SIZE), pygame.SRCALPHA)
                            surf.fill((r, g, b))
                            self.sprites[key] = surf
                        else:
                            self.sprites[key] = None
                    except Exception:
                        self.sprites[key] = None
                else:
                    self.sprites[key] = None

    def get_sprite(self, key: str):
        return self.sprites.get(key)


class Renderer:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
        pygame.display.set_caption("Painkiller: Pain Domain")
        self.clock = pygame.time.Clock()

        self.font_small = pygame.font.Font(None, FONT_SIZE_SMALL)
        self.font = pygame.font.Font(None, FONT_SIZE_NORMAL)
        self.font_large = pygame.font.Font(None, FONT_SIZE_LARGE)

        self.assets = AssetManager()

    def render(self, state: dict, ui_state: dict):
        self.screen.fill(COLORS["bg"])

        map_data = state.get("map", {}) or {}
        self.draw_map(map_data)

        self.draw_items(state.get("items", []))
        self.draw_mobs(state.get("mobs", []))

        player = state.get("player", {}) or {}
        if player:
            self.draw_player(player)

        self.draw_side_panel(player, ui_state)

        mouse = pygame.mouse.get_pos()
        self.draw_tooltip_if_needed(ui_state.get("skill_hover_text"), mouse)

        pygame.display.flip()
        self.clock.tick(FPS)

    def draw_map(self, map_data: dict):
        width = map_data.get("width", GRID_WIDTH)
        height = map_data.get("height", GRID_HEIGHT)
        walls = map_data.get("walls", [[False] * width for _ in range(height)])

        for y in range(height):
            for x in range(width):
                rect = pygame.Rect(x * CELL_SIZE, y * CELL_SIZE, CELL_SIZE, CELL_SIZE)
                color = COLORS["wall"] if walls[y][x] else COLORS["floor"]
                pygame.draw.rect(self.screen, color, rect)
                pygame.draw.rect(self.screen, COLORS["grid"], rect, 1)

    def draw_player(self, player_data: dict):
        pos = player_data.get("position")
        if isinstance(pos, dict):
            x, y = pos.get("x", 0), pos.get("y", 0)
        else:
            x, y = pos

        sprite = self.assets.get_sprite("player")
        # Центрируем спрайт в клетке
        cell_rect = pygame.Rect(x * CELL_SIZE, y * CELL_SIZE, CELL_SIZE, CELL_SIZE)
        if sprite:
            # Масштабируем до SPRITE_SIZE
            scaled = pygame.transform.smoothscale(sprite, (SPRITE_SIZE, SPRITE_SIZE))
            # Позиционируем по центру клетки
            blit_x = cell_rect.centerx - SPRITE_SIZE // 2
            blit_y = cell_rect.centery - SPRITE_SIZE // 2
            self.screen.blit(scaled, (blit_x, blit_y))
        else:
            pygame.draw.rect(self.screen, COLORS["player"], cell_rect)
            pygame.draw.rect(self.screen, (60, 180, 120), cell_rect, 3)

    def draw_mobs(self, mobs_data: list):
        for mob in mobs_data:
            if "render_pos" in mob:
                xf, yf = mob["render_pos"]
            else:
                pos = mob.get("position")
                if isinstance(pos, dict):
                    xf, yf = pos.get("x", 0), pos.get("y", 0)
                else:
                    try:
                        xf, yf = pos[0], pos[1]
                    except (TypeError, IndexError):
                        continue

            key = mob.get("type") or "mob"
            sprite = self.assets.get_sprite(key)
            # Определяем прямоугольник клетки (для логики и текста HP)
            cell_rect = pygame.Rect(xf * CELL_SIZE, yf * CELL_SIZE, CELL_SIZE, CELL_SIZE)

            if sprite:
                scaled = pygame.transform.smoothscale(sprite, (SPRITE_SIZE, SPRITE_SIZE))
                blit_x = cell_rect.centerx - SPRITE_SIZE // 2
                blit_y = cell_rect.centery - SPRITE_SIZE // 2
                self.screen.blit(scaled, (blit_x, blit_y))
            else:
                # Рисуем прямоугольник-заглушку с отступом
                rect = pygame.Rect(cell_rect.x + 4, cell_rect.y + 4, CELL_SIZE - 8, CELL_SIZE - 8)
                pygame.draw.rect(self.screen, COLORS["mob"], rect)
                pygame.draw.rect(self.screen, (180, 40, 40), rect, 2)

            # HP текст – рисуем поверх, можно сместить вниз
            hp_text = f"{mob.get('hp', '?')}/{mob.get('max_hp', '?')}"
            surf = self.font_small.render(hp_text, True, COLORS["text"])
            # Позиционируем текст внизу клетки (не поверх спрайта)
            self.screen.blit(surf, (cell_rect.x + 4, cell_rect.y + CELL_SIZE - 20))

    def draw_items(self, items_data: list):
        for item in items_data:
            pos = item.get("position")
            if isinstance(pos, dict):
                x, y = pos.get("x", 0), pos.get("y", 0)
            else:
                x, y = pos
            key = item.get("type") or "item"
            sprite = self.assets.get_sprite(key)
            rect = pygame.Rect(x * CELL_SIZE + 10, y * CELL_SIZE + 10, CELL_SIZE - 20, CELL_SIZE - 20)
            if sprite:
                surf = pygame.transform.smoothscale(sprite, (rect.w, rect.h))
                self.screen.blit(surf, rect.topleft)
            else:
                pygame.draw.rect(self.screen, COLORS["item"], rect)
                pygame.draw.rect(self.screen, (200, 180, 50), rect, 2)

    def skill_slot_rects(self):
        title_y = PORTRAIT_SIZE + UI_PADDING * 2
        slot_x = MAP_PIXEL_WIDTH + UI_PADDING
        slot_y = title_y + 44
        rects = []
        for i in range(4):
            slot_rect = pygame.Rect(slot_x + i * (SKILL_SLOT_SIZE + SKILL_GAP), slot_y, SKILL_SLOT_SIZE, SKILL_SLOT_SIZE)
            rects.append(slot_rect)
        return rects

    def draw_side_panel(self, player: dict, ui_state: dict):
        panel_rect = pygame.Rect(MAP_PIXEL_WIDTH, 0, PANEL_WIDTH, WINDOW_HEIGHT)
        pygame.draw.rect(self.screen, COLORS["panel_bg"], panel_rect)
        pygame.draw.rect(self.screen, COLORS["panel_border"], panel_rect, 2)

        x = MAP_PIXEL_WIDTH + UI_PADDING
        y = UI_PADDING

        portrait_rect = pygame.Rect(x, y, PORTRAIT_SIZE, PORTRAIT_SIZE)
        pygame.draw.rect(self.screen, (36, 36, 48), portrait_rect)
        pygame.draw.rect(self.screen, (72, 72, 88), portrait_rect, 3)
        sprite_key = player.get("sprite") or "player"
        sprite = self.assets.get_sprite(sprite_key)
        if sprite:
            surf = pygame.transform.smoothscale(sprite, (PORTRAIT_SIZE - 8, PORTRAIT_SIZE - 8))
            self.screen.blit(surf, (portrait_rect.x + 4, portrait_rect.y + 4))

        name = player.get("name", "Hero")
        name_surf = self.font_large.render(name, True, COLORS["text"])
        self.screen.blit(name_surf, (x + PORTRAIT_SIZE + UI_PADDING, y + 8))

        info_y = y + 44
        hp = player.get("hp", 0)
        max_hp = player.get("max_hp", 1)
        self.draw_stat_row(x + PORTRAIT_SIZE + UI_PADDING, info_y, "HP", hp, max_hp, COLORS["health"])
        info_y += 36

        fury = player.get("fury", 0)
        max_fury = player.get("max_fury", 10)
        self.draw_stat_row(x + PORTRAIT_SIZE + UI_PADDING, info_y, "Fury", fury, max_fury, COLORS["fury"])
        info_y += 36

        sin = player.get("sin", 0)
        sin_text = f"Sin: {sin}"
        self.screen.blit(self.font.render(sin_text, True, COLORS["sin"]), (x + PORTRAIT_SIZE + UI_PADDING, info_y))
        info_y += 36

        ap = player.get("ap", 0)
        max_ap = player.get("max_ap", 5)
        ap_text = f"AP: {ap}/{max_ap}"
        self.screen.blit(self.font.render(ap_text, True, COLORS["accent"]), (x + PORTRAIT_SIZE + UI_PADDING, info_y))
        info_y += 36

        self.draw_skills(player.get("skills", []), ui_state, player)
        self.draw_inventory(player.get("inventory", []))
        self.draw_action_log(ui_state.get("action_log", []))
        self.draw_message(ui_state.get("message", ""))

    def draw_stat_row(self, x: int, y: int, label: str, value: int, maximum: int, color: tuple):
        self.screen.blit(self.font.render(f"{label}: {value}/{maximum}", True, color), (x, y))
        bar_x = x
        bar_y = y + 22
        bar_w = PANEL_WIDTH - PORTRAIT_SIZE - UI_PADDING * 3
        bar_h = 18
        ratio = max(0.0, min(1.0, value / maximum if maximum else 0))
        pygame.draw.rect(self.screen, (30, 30, 45), (bar_x, bar_y, bar_w, bar_h))
        pygame.draw.rect(self.screen, color, (bar_x, bar_y, int(bar_w * ratio), bar_h))
        pygame.draw.rect(self.screen, COLORS["panel_border"], (bar_x, bar_y, bar_w, bar_h), 2)

    def draw_skills(self, skills: list, ui_state: dict, player: dict):
        title_y = PORTRAIT_SIZE + UI_PADDING * 2
        self.screen.blit(self.font_large.render("Skills", True, COLORS["text"]), (MAP_PIXEL_WIDTH + UI_PADDING, title_y))

        slot_x = MAP_PIXEL_WIDTH + UI_PADDING
        slot_y = title_y + 44
        selected_slot = ui_state.get("selected_skill")
        mouse = pygame.mouse.get_pos()
        ui_state["skill_hover_text"] = None
        player_fury = player.get("fury", 0)

        for i in range(4):
            slot_rect = pygame.Rect(slot_x + i * (SKILL_SLOT_SIZE + SKILL_GAP), slot_y, SKILL_SLOT_SIZE, SKILL_SLOT_SIZE)
            pygame.draw.rect(self.screen, (50, 50, 70), slot_rect)
            pygame.draw.rect(self.screen, COLORS["panel_border"], slot_rect, 2)
            if i < len(skills):
                skill = skills[i]
                name = skill.get("name", "Skill")
                txt = self.font_small.render(name[:16], True, COLORS["text"])
                self.screen.blit(txt, (slot_rect.x + 8, slot_rect.y + 8))
                cost = skill.get("fury_cost", 0)
                cd = skill.get("current_cooldown", 0)
                bottom = f"{cost}f" + (f" CD{cd}" if cd else "")
                self.screen.blit(self.font_small.render(bottom, True, COLORS["text"]), (slot_rect.x + 8, slot_rect.y + SKILL_SLOT_SIZE - 22))
                if slot_rect.collidepoint(mouse):
                    desc = skill.get("description", "No description")
                    ui_state["skill_hover_text"] = f"{skill.get('name','Skill')}: {desc}"
                unavailable = (cd and cd > 0) or (player_fury < cost)
                if unavailable:
                    s = pygame.Surface((SKILL_SLOT_SIZE, SKILL_SLOT_SIZE), pygame.SRCALPHA)
                    s.fill((10, 10, 10, 180))
                    self.screen.blit(s, slot_rect.topleft)
                    if cd and cd > 0:
                        cd_surf = self.font_large.render(str(cd), True, (220, 220, 220))
                        self.screen.blit(cd_surf, (slot_rect.centerx - cd_surf.get_width()//2, slot_rect.centery - cd_surf.get_height()//2))
            else:
                self.screen.blit(self.font_small.render("Empty", True, COLORS["text"]), (slot_rect.x + 8, slot_rect.y + 8))

            label = self.font_small.render(str(i + 1), True, COLORS["accent"])
            self.screen.blit(label, (slot_rect.right - 22, slot_rect.bottom - 24))

            if selected_slot == i + 1:
                pygame.draw.rect(self.screen, COLORS["accent"], slot_rect, 4)

    def draw_inventory(self, inventory: list):
        title_y = PORTRAIT_SIZE + UI_PADDING * 2 + SKILL_SLOT_SIZE + 84
        self.screen.blit(self.font_large.render("Inventory", True, COLORS["text"]), (MAP_PIXEL_WIDTH + UI_PADDING, title_y))

        inv_x = MAP_PIXEL_WIDTH + UI_PADDING
        inv_y = title_y + 44
        for i in range(6):
            item_rect = pygame.Rect(inv_x + i * (INVENTORY_SLOT_SIZE + INVENTORY_GAP), inv_y, INVENTORY_SLOT_SIZE, INVENTORY_SLOT_SIZE)
            pygame.draw.rect(self.screen, (45, 45, 60), item_rect)
            pygame.draw.rect(self.screen, COLORS["panel_border"], item_rect, 2)
            if i < len(inventory):
                item = inventory[i]
                name = item.get("name", "Item")
                key = item.get("type") or "item"
                sprite = self.assets.get_sprite(key)
                if sprite:
                    surf = pygame.transform.smoothscale(sprite, (INVENTORY_SLOT_SIZE - 8, INVENTORY_SLOT_SIZE - 8))
                    self.screen.blit(surf, (item_rect.x + 4, item_rect.y + 4))
                else:
                    self.screen.blit(self.font_small.render(name[:12], True, COLORS["text"]), (item_rect.x + 4, item_rect.y + 8))
                    self.screen.blit(self.font_small.render(f"ID {item.get('id', '?')}", True, COLORS["text"]), (item_rect.x + 4, item_rect.y + 28))
            else:
                self.screen.blit(self.font_small.render("Empty", True, COLORS["text"]), (item_rect.x + 8, item_rect.y + 16))

    def draw_action_log(self, log: list):
        x = MAP_PIXEL_WIDTH + UI_PADDING
        inv_title_y = PORTRAIT_SIZE + UI_PADDING * 2 + SKILL_SLOT_SIZE + 84
        inv_y = inv_title_y + 44
        inv_bottom = inv_y + INVENTORY_SLOT_SIZE
        log_y = inv_bottom + 12
        box = pygame.Rect(x, log_y, PANEL_WIDTH - UI_PADDING * 2, WINDOW_HEIGHT - log_y - 20)
        pygame.draw.rect(self.screen, (22, 22, 32), box)
        pygame.draw.rect(self.screen, COLORS["panel_border"], box, 1)
        lines = log[-12:]
        for i, line in enumerate(reversed(lines)):
            self.screen.blit(self.font_small.render(line, True, COLORS["text"]), (box.x + 8, box.y + 8 + i * 18))

    def draw_message(self, message: str):
        if not message:
            return
        box = pygame.Rect(MAP_PIXEL_WIDTH + UI_PADDING, WINDOW_HEIGHT - 160, PANEL_WIDTH - UI_PADDING * 2, 140)
        pygame.draw.rect(self.screen, (30, 30, 40), box)
        pygame.draw.rect(self.screen, COLORS["panel_border"], box, 2)
        lines = message.split("\n")[:6]
        for i, line in enumerate(lines):
            self.screen.blit(self.font.render(line, True, COLORS["accent"]), (box.x + 12, box.y + 12 + i * 22))

    def draw_tooltip_if_needed(self, text: str, mouse_pos):
        if not text:
            return
        surf = self.font_small.render(text, True, COLORS["text"])
        padding = 8
        rect = pygame.Rect(mouse_pos[0] + 12, mouse_pos[1] + 12, surf.get_width() + padding * 2, surf.get_height() + padding * 2)
        pygame.draw.rect(self.screen, (20, 20, 28), rect)
        pygame.draw.rect(self.screen, COLORS["panel_border"], rect, 1)
        self.screen.blit(surf, (rect.x + padding, rect.y + padding))

    def quit(self):
        pygame.quit()