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
        # Загружаем все PNG файлы из папки assets
        if self.root.exists():
            for file_path in self.root.glob("*.png"):
                key = file_path.stem  # имя файла без расширения
                try:
                    surf = pygame.image.load(str(file_path)).convert_alpha()
                    self.sprites[key] = surf
                    print(f"Loaded sprite: {key}")
                except Exception as e:
                    print(f"Failed to load {key}: {e}")
                    self.sprites[key] = None
        else:
            print(f"Assets folder not found: {self.root}")
        
        # Загружаем спрайты из DEFAULT_SPRITES (для совместимости с txt-конфигами)
        for key in DEFAULT_SPRITES.keys():
            if key not in self.sprites:
                f = self.root / f"{key}.png"
                if f.exists():
                    try:
                        surf = pygame.image.load(str(f)).convert_alpha()
                        self.sprites[key] = surf
                        print(f"Loaded sprite (legacy): {key}")
                    except Exception:
                        self.sprites[key] = None
                else:
                    # пробуем txt-конфиг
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
    def __init__(self, game_ui):
        pygame.init()
        self.game_ui = game_ui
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
        
        self.draw_effects(self.game_ui.effects)

        self.draw_side_panel(player, ui_state)

        mouse = pygame.mouse.get_pos()
        self.draw_tooltip_if_needed(ui_state.get("skill_hover_text"), mouse)

        pygame.display.flip()
        self.clock.tick(FPS)

    def draw_map(self, map_data: dict):
        width = map_data.get("width", GRID_WIDTH)
        height = map_data.get("height", GRID_HEIGHT)
        walls = map_data.get("walls", [[False] * width for _ in range(height)])
        doors = map_data.get("doors", [])

        # Спрайты для текущего уровня
        floor_sprite = self.assets.get_sprite(f"floor{self.game_ui.current_level}")
        wall_sprite = self.assets.get_sprite(f"wall{self.game_ui.current_level}")

        # Спрайты дверей
        door_closed_sprite = self.assets.get_sprite("door_closed")
        door_open_sprite = self.assets.get_sprite("door_open")

        for y in range(height):
            for x in range(width):
                rect = pygame.Rect(x * CELL_SIZE, y * CELL_SIZE, CELL_SIZE, CELL_SIZE)
                if walls[y][x]:
                    if wall_sprite:
                        scaled = pygame.transform.smoothscale(wall_sprite, (CELL_SIZE, CELL_SIZE))
                        self.screen.blit(scaled, rect.topleft)
                    else:
                        pygame.draw.rect(self.screen, COLORS["wall"], rect)
                else:
                    if floor_sprite:
                        scaled = pygame.transform.smoothscale(floor_sprite, (CELL_SIZE, CELL_SIZE))
                        self.screen.blit(scaled, rect.topleft)
                    else:
                        pygame.draw.rect(self.screen, COLORS["floor"], rect)

        # Отрисовка дверей поверх всего (но под игроком и врагами)
        for door in doors:
            pos = door.get("position")
            if pos:
                x = pos.get("x", 0)
                y = pos.get("y", 0)
                rect = pygame.Rect(x * CELL_SIZE, y * CELL_SIZE, CELL_SIZE, CELL_SIZE)
                is_open = door.get("is_open", False)
                if is_open:
                    sprite = door_open_sprite
                else:
                    sprite = door_closed_sprite
                if sprite:
                    scaled = pygame.transform.smoothscale(sprite, (CELL_SIZE, CELL_SIZE))
                    self.screen.blit(scaled, rect.topleft)
                else:
                    # fallback: цветной прямоугольник
                    color = (0, 200, 0) if is_open else (200, 100, 0)
                    pygame.draw.rect(self.screen, color, rect)
                    pygame.draw.rect(self.screen, (255, 255, 255), rect, 2)

    def draw_player(self, player_data: dict):
        pos = player_data.get("position")
        if isinstance(pos, dict):
            x, y = pos.get("x", 0), pos.get("y", 0)
        else:
            x, y = pos

        sprite = self.assets.get_sprite("player")
        cell_rect = pygame.Rect(x * CELL_SIZE, y * CELL_SIZE, CELL_SIZE, CELL_SIZE)
        if sprite:
            scaled = pygame.transform.smoothscale(sprite, (SPRITE_SIZE, SPRITE_SIZE))
            blit_x = cell_rect.centerx - SPRITE_SIZE // 2
            blit_y = cell_rect.centery - SPRITE_SIZE // 2
            self.screen.blit(scaled, (blit_x, blit_y))
        else:
            pygame.draw.rect(self.screen, COLORS["player"], cell_rect)
            pygame.draw.rect(self.screen, (60, 180, 120), cell_rect, 3)
            
    def draw_effects(self, effects):
        """Рисует активные эффекты (decal) с пульсацией"""
        now = pygame.time.get_ticks()
        sprite = self.assets.get_sprite("decal")  # загружаем decal.png
        if not sprite:
            return
        for effect in effects[:]:
            elapsed = now - effect["start_time"]
            if elapsed > effect["duration"]:
                effects.remove(effect)
                continue
            progress = elapsed / effect["duration"]  # 0..1
            # Масштаб: 0.5 -> 1.0 -> 0.5
            if progress < 0.3:
                scale = EFFECT_START_SCALE + (EFFECT_MAX_SCALE - EFFECT_START_SCALE) * (progress / 0.3)
            elif progress < 0.7:
                scale = EFFECT_MAX_SCALE
            else:
                scale = EFFECT_MAX_SCALE - (EFFECT_MAX_SCALE - EFFECT_START_SCALE) * ((progress - 0.7) / 0.3)
            x = effect["x"] * CELL_SIZE + CELL_SIZE // 2
            y = effect["y"] * CELL_SIZE + CELL_SIZE // 2
            size = int(CELL_SIZE * scale)
            scaled = pygame.transform.smoothscale(sprite, (size, size))
            rect = scaled.get_rect(center=(x, y))
            self.screen.blit(scaled, rect)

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
            cell_rect = pygame.Rect(xf * CELL_SIZE, yf * CELL_SIZE, CELL_SIZE, CELL_SIZE)

            if sprite:
                scaled = pygame.transform.smoothscale(sprite, (SPRITE_SIZE, SPRITE_SIZE))
                blit_x = cell_rect.centerx - SPRITE_SIZE // 2
                blit_y = cell_rect.centery - SPRITE_SIZE // 2
                self.screen.blit(scaled, (blit_x, blit_y))
            else:
                rect = pygame.Rect(cell_rect.x + 4, cell_rect.y + 4, CELL_SIZE - 8, CELL_SIZE - 8)
                pygame.draw.rect(self.screen, COLORS["mob"], rect)
                pygame.draw.rect(self.screen, (180, 40, 40), rect, 2)

            hp_text = f"{mob.get('hp', '?')}/{mob.get('max_hp', '?')}"
            surf = self.font_small.render(hp_text, True, COLORS["text"])
            self.screen.blit(surf, (cell_rect.x + 4, cell_rect.y + CELL_SIZE - 20))

    def draw_items(self, items_data: list):
        for item in items_data:
            pos = item.get("position")
            if isinstance(pos, dict):
                x, y = pos.get("x", 0), pos.get("y", 0)
            else:
                x, y = pos
            item_type = item.get("type", "")
            if item_type == "chest":
                # Используем специальный спрайт для сундука
                sprite = self.assets.get_sprite(CHEST_FILENAME.replace(".png", ""))
                if not sprite:
                    sprite = self.assets.get_sprite("chest")
            else:
                sprite = self.assets.get_sprite(item_type)
            sprite = self.assets.get_sprite(CHEST_FILENAME.replace(".png", ""))
            # sprite = self.assets.get_sprite(item_type)#пока что для всех предметов, но в будущем можно будет по типу выбирать разные спрайты
            rect = pygame.Rect(x * CELL_SIZE + 10, y * CELL_SIZE + 10, CELL_SIZE - 20, CELL_SIZE - 20)
            if sprite:
                surf = pygame.transform.smoothscale(sprite, (rect.w, rect.h))
                self.screen.blit(surf, rect.topleft)
            else:
                pygame.draw.rect(self.screen, COLORS["item"], rect)
                pygame.draw.rect(self.screen, (200, 180, 50), rect, 2)

    def draw_side_panel(self, player: dict, ui_state: dict):
        panel_rect = pygame.Rect(MAP_PIXEL_WIDTH, 0, PANEL_WIDTH, WINDOW_HEIGHT)
        pygame.draw.rect(self.screen, COLORS["panel_bg"], panel_rect)
        pygame.draw.rect(self.screen, COLORS["panel_border"], panel_rect, 2)

        x = MAP_PIXEL_WIDTH + UI_PADDING
        y = UI_PADDING

        # Портрет
        portrait_rect = pygame.Rect(x, y, PORTRAIT_SIZE, PORTRAIT_SIZE)
        pygame.draw.rect(self.screen, (36, 36, 48), portrait_rect)
        pygame.draw.rect(self.screen, (72, 72, 88), portrait_rect, 3)
        # sprite_key = player.get("sprite") or "player"
        # sprite = self.assets.get_sprite(sprite_key)
        # if sprite:
        #     surf = pygame.transform.smoothscale(sprite, (PORTRAIT_SIZE - 8, PORTRAIT_SIZE - 8))
        #     self.screen.blit(surf, (portrait_rect.x + 4, portrait_rect.y + 4))
        portrait_sprite = self.assets.get_sprite("portrait")
        if not portrait_sprite:
            portrait_sprite = self.assets.get_sprite("player")  # fallback
        if portrait_sprite:
            surf = pygame.transform.smoothscale(portrait_sprite, (PORTRAIT_ICON_SIZE, PORTRAIT_ICON_SIZE))
            self.screen.blit(surf, (portrait_rect.x + 4, portrait_rect.y + 4))

        # Имя
        name = player.get("name", "Sinner")
        name_surf = self.font_large.render(name, True, COLORS["text"])
        self.screen.blit(name_surf, (x + PORTRAIT_SIZE + UI_PADDING, y + 8))

        # Статы: HP, Fury, Sin, AP
        stats_x = x + PANEL_STATS_X_OFFSET
        stats_y = y + 44

        hp = player.get("hp", 0)
        max_hp = player.get("max_hp", 1)
        self.draw_stat_row(stats_x, stats_y, "HP", hp, max_hp, COLORS["health"], STAT_BAR_WIDTH)

        fury = player.get("fury", 0)
        max_fury = player.get("max_fury", 10)
        self.draw_stat_row(stats_x, stats_y + STAT_ROW_HEIGHT, "Fury", fury, max_fury, COLORS["fury"], STAT_BAR_WIDTH)

        sin = player.get("sin", 0)
        sin_text = f"Sin: {sin}"
        self.screen.blit(self.font.render(sin_text, True, COLORS["sin"]), (stats_x, stats_y + STAT_ROW_HEIGHT * 2))

        ap = player.get("ap", 0)
        max_ap = player.get("max_ap", 5)
        ap_text = f"AP: {ap}/{max_ap}"
        self.screen.blit(self.font.render(ap_text, True, COLORS["accent"]), (stats_x + 120, stats_y + STAT_ROW_HEIGHT * 2))

        # Скиллы (вертикальный список)
        self.draw_skills(player.get("skills", []), ui_state, player, x, y + PANEL_SKILLS_START_Y)

        # Инвентарь (вертикальный список)
        self.draw_inventory(player.get("inventory", []), x, y + PANEL_INVENTORY_START_Y)

        # Сообщение (одна строка внизу)
        self.draw_message(ui_state.get("message", ""), x, WINDOW_HEIGHT - MESSAGE_BOTTOM_OFFSET)

    def draw_stat_row(self, x: int, y: int, label: str, value: int, maximum: int, color: tuple, width: int):
        self.screen.blit(self.font.render(f"{label}: {value}/{maximum}", True, color), (x, y))
        bar_x = x
        bar_y = y + 22
        bar_w = width
        bar_h = 14
        ratio = max(0.0, min(1.0, value / maximum if maximum else 0))
        pygame.draw.rect(self.screen, (30, 30, 45), (bar_x, bar_y, bar_w, bar_h))
        pygame.draw.rect(self.screen, color, (bar_x, bar_y, int(bar_w * ratio), bar_h))
        pygame.draw.rect(self.screen, COLORS["panel_border"], (bar_x, bar_y, bar_w, bar_h), 2)

    def draw_skills(self, skills: list, ui_state: dict, player: dict, panel_x: int, start_y: int):
        # Заголовок
        self.screen.blit(self.font_large.render("Skills", True, COLORS["text"]), (panel_x, start_y))
        slot_width = PANEL_WIDTH - 2 * UI_PADDING
        slot_height = SKILL_SLOT_HEIGHT
        slot_gap = SKILL_SLOT_GAP
        selected_slot = ui_state.get("selected_skill")
        mouse = pygame.mouse.get_pos()
        ui_state["skill_hover_text"] = None
        player_fury = player.get("fury", 0)

        for i in range(4):
            y = start_y + 30 + i * (slot_height + slot_gap)
            slot_rect = pygame.Rect(panel_x, y, slot_width, slot_height)
            pygame.draw.rect(self.screen, (50, 50, 70), slot_rect, border_radius=8)
            pygame.draw.rect(self.screen, COLORS["panel_border"], slot_rect, 2, border_radius=8)

            if i < len(skills):
                skill = skills[i]
                # Иконка
                icon = None
                skill_id = skill.get("id")
                if skill_id:
                    icon = self.assets.get_sprite(f"skill_{skill_id}")
                if not icon:
                    # Пробуем по имени (приводим к нижнему регистру, заменяем пробелы)
                    skill_name = skill.get("name", "").lower().replace(" ", "_")
                    icon = self.assets.get_sprite(f"skill_{skill_name}")
                    
                if not icon:
                    icon = skill.get("icon")  # старый способ (если был загружен)
                if icon:
                    scaled_icon = pygame.transform.smoothscale(icon, (SKILL_ICON_SIZE, SKILL_ICON_SIZE))
                    self.screen.blit(scaled_icon, (slot_rect.x + 8, slot_rect.y + (slot_height - SKILL_ICON_SIZE)//2))
                else:
                    pygame.draw.rect(self.screen, (80, 80, 100), (slot_rect.x + 8, slot_rect.y + (slot_height - SKILL_ICON_SIZE)//2, SKILL_ICON_SIZE, SKILL_ICON_SIZE), border_radius=4)

                # Название
                name = skill.get("name", "Skill")
                name_surf = self.font.render(name, True, COLORS["text"])
                self.screen.blit(name_surf, (slot_rect.x + SKILL_NAME_OFFSET_X, slot_rect.y + 12))

                # Описание
                desc = skill.get("description", "")
                if len(desc) > SKILL_DESCR_LENGTH:
                    desc = desc[:SKILL_DESCR_LENGTH-3] + "..."
                desc_surf = self.font_small.render(desc, True, COLORS["text"])
                self.screen.blit(desc_surf, (slot_rect.x + SKILL_NAME_OFFSET_X, slot_rect.y + SKILL_DESC_OFFSET_Y))

                # Стоимость и кулдаун
                cost = skill.get("fury_cost", 0)
                cd = skill.get("current_cooldown", 0)
                bottom_text = f"Cost: {cost}f" + (f"  CD:{cd}" if cd else "")
                bottom_surf = self.font_small.render(bottom_text, True, COLORS["accent"])
                self.screen.blit(bottom_surf, (slot_rect.x + SKILL_NAME_OFFSET_X, slot_rect.y + SKILL_COST_OFFSET_Y))

                # Ховер тултип
                if slot_rect.collidepoint(mouse):
                    ui_state["skill_hover_text"] = f"{skill.get('name','Skill')}: {skill.get('description','')}"

                # Затемнение
                unavailable = (cd > 0) or (player_fury < cost)
                if unavailable:
                    overlay = pygame.Surface((slot_width, slot_height), pygame.SRCALPHA)
                    overlay.fill((10, 10, 10, 180))
                    self.screen.blit(overlay, slot_rect.topleft)
                    if cd > 0:
                        cd_surf = self.font_large.render(str(cd), True, (255, 255, 255))
                        self.screen.blit(cd_surf, (slot_rect.centerx - cd_surf.get_width() // 2, slot_rect.centery - cd_surf.get_height() // 2))
            else:
                empty_text = self.font.render("Empty", True, COLORS["text"])
                self.screen.blit(empty_text, (slot_rect.x + 10, slot_rect.y + 30))

            # Номер слота
            num_surf = self.font_small.render(str(i + 1), True, COLORS["accent"])
            self.screen.blit(num_surf, (slot_rect.right - 22, slot_rect.bottom - 24))

            # Рамка выбранного скилла
            if selected_slot == i + 1:
                pygame.draw.rect(self.screen, COLORS["accent"], slot_rect, 4, border_radius=8)

    def draw_inventory(self, inventory: list, panel_x: int, start_y: int):
        self.screen.blit(self.font_large.render("Inventory", True, COLORS["text"]), (panel_x, start_y))
        slot_width = PANEL_WIDTH - 2 * UI_PADDING
        slot_height = INVENTORY_SLOT_HEIGHT
        slot_gap = INVENTORY_SLOT_GAP

        for i in range(6):
            y = start_y + 30 + i * (slot_height + slot_gap)
            slot_rect = pygame.Rect(panel_x, y, slot_width, slot_height)
            pygame.draw.rect(self.screen, (45, 45, 60), slot_rect, border_radius=6)
            pygame.draw.rect(self.screen, COLORS["panel_border"], slot_rect, 1, border_radius=6)

            if i < len(inventory):
                item = inventory[i]
                name = item.get("name", "Item")
                key = item.get("type") or "item"
                sprite = self.assets.get_sprite(key)
                if sprite:
                    surf = pygame.transform.smoothscale(sprite, (INVENTORY_ICON_SIZE, INVENTORY_ICON_SIZE))
                    self.screen.blit(surf, (slot_rect.x + 6, slot_rect.y + (slot_height - INVENTORY_ICON_SIZE)//2))
                else:
                    pygame.draw.rect(self.screen, (80, 80, 100), (slot_rect.x + 6, slot_rect.y + (slot_height - INVENTORY_ICON_SIZE)//2, INVENTORY_ICON_SIZE, INVENTORY_ICON_SIZE), border_radius=4)
                name_surf = self.font_small.render(name, True, COLORS["text"])
                self.screen.blit(name_surf, (slot_rect.x + INVENTORY_ICON_SIZE + 14, slot_rect.y + (slot_height - self.font_small.get_height())//2))
            else:
                empty_text = self.font_small.render("Empty", True, COLORS["text"])
                self.screen.blit(empty_text, (slot_rect.x + 10, slot_rect.y + 14))

    def draw_message(self, message: str, panel_x: int, y: int):
        if not message:
            return
        box = pygame.Rect(panel_x, y, PANEL_WIDTH - 2 * UI_PADDING, MESSAGE_BOX_HEIGHT)
        pygame.draw.rect(self.screen, (30, 30, 40), box, border_radius=6)
        pygame.draw.rect(self.screen, COLORS["panel_border"], box, 1, border_radius=6)
        if len(message) > 45:
            message = message[:42] + "..."
        msg_surf = self.font.render(message, True, COLORS["accent"])
        self.screen.blit(msg_surf, (box.x + 12, box.y + 10))

    # Остальные старые методы (не используются, но оставлены для совместимости)
    def skill_slot_rects(self):
        title_y = PORTRAIT_SIZE + UI_PADDING * 2
        slot_x = MAP_PIXEL_WIDTH + UI_PADDING
        slot_y = title_y + 44
        rects = []
        for i in range(4):
            slot_rect = pygame.Rect(slot_x + i * (SKILL_SLOT_SIZE + SKILL_GAP), slot_y, SKILL_SLOT_SIZE, SKILL_SLOT_SIZE)
            rects.append(slot_rect)
        return rects

    def draw_action_log(self, log: list):
        # Метод больше не используется, но оставлен для совместимости
        pass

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