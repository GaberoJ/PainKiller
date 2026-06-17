import requests
import pygame
from constants import *

class InputHandler:
    def __init__(self, game_ui):
        self.base_url = GAME_SERVICE_URL
        self.game_ui = game_ui
        self.selected_skill = None

    def handle_event(self, event, ui_state, state):
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                if self.game_ui.game_active:
                    self.game_ui.game_active = False
                    self.game_ui.show_menu = True
                    self.game_ui.has_saved_game = True
                    if self.game_ui.menu:
                        self.game_ui.menu.update_has_saved_game(True)
                return

            if event.key in (pygame.K_1, pygame.K_KP1):
                self.select_skill(1, ui_state)
            elif event.key in (pygame.K_2, pygame.K_KP2):
                self.select_skill(2, ui_state)
            elif event.key in (pygame.K_3, pygame.K_KP3):
                self.select_skill(3, ui_state)
            elif event.key in (pygame.K_4, pygame.K_KP4):
                self.select_skill(4, ui_state)
            elif event.key == pygame.K_SPACE:
                self.send_action("action/skip_turn", {}, ui_state, state)
            elif event.key == pygame.K_d:
                self.send_action("action/defend", {}, ui_state, state)
            elif event.key == pygame.K_UP:
                self.send_action("move", {"direction": "up"}, ui_state, state)
            elif event.key == pygame.K_DOWN:
                self.send_action("move", {"direction": "down"}, ui_state, state)
            elif event.key == pygame.K_LEFT:
                self.send_action("move", {"direction": "left"}, ui_state, state)
            elif event.key == pygame.K_RIGHT:
                self.send_action("move", {"direction": "right"}, ui_state, state)
            elif event.key == pygame.K_e or event.key == pygame.K_RETURN:
                self.send_action("end_turn", {}, ui_state, state)

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            mx, my = event.pos
            if mx >= MAP_PIXEL_WIDTH:
                self.handle_panel_click(mx, my, ui_state, state)
            else:
                self.handle_map_click(mx, my, ui_state, state)

    # def handle_panel_click(self, mx, my, ui_state, state):
    #     panel_left = MAP_PIXEL_WIDTH
    #     skill_area_top = PORTRAIT_SIZE + UI_PADDING * 2 + 44
    #     if skill_area_top <= my <= skill_area_top + SKILL_SLOT_SIZE:
    #         for i in range(4):
    #             rect = pygame.Rect(panel_left + UI_PADDING + i * (SKILL_SLOT_SIZE + SKILL_GAP), skill_area_top, SKILL_SLOT_SIZE, SKILL_SLOT_SIZE)
    #             if rect.collidepoint(mx, my):
    #                 self.select_skill(i + 1, ui_state)
    #                 return
    #     inv_top = skill_area_top + SKILL_SLOT_SIZE + 84
    #     if inv_top <= my <= inv_top + INVENTORY_SLOT_SIZE:
    #         for i in range(6):
    #             rect = pygame.Rect(panel_left + UI_PADDING + i * (INVENTORY_SLOT_SIZE + INVENTORY_GAP), inv_top, INVENTORY_SLOT_SIZE, INVENTORY_SLOT_SIZE)
    #             if rect.collidepoint(mx, my):
    #                 self.use_inventory_slot(i + 1, ui_state, state)
    #                 return

    def handle_panel_click(self, mx, my, ui_state, state):
        panel_left = MAP_PIXEL_WIDTH
        # Слоты скиллов (вертикальные)
        skills_start_y = UI_PADDING + PANEL_SKILLS_START_Y + 30   # +30 из draw_skills
        slot_height = SKILL_SLOT_HEIGHT
        slot_gap = SKILL_SLOT_GAP
        for i in range(4):
            slot_y = skills_start_y + i * (slot_height + slot_gap)
            slot_rect = pygame.Rect(panel_left + UI_PADDING, slot_y, PANEL_WIDTH - 2 * UI_PADDING, slot_height)
            if slot_rect.collidepoint(mx, my):
                self.select_skill(i + 1, ui_state)
                return
        # Слоты инвентаря (вертикальные)
        inv_start_y = UI_PADDING + PANEL_INVENTORY_START_Y + 30   # +30 из draw_inventory
        inv_slot_height = INVENTORY_SLOT_HEIGHT
        inv_slot_gap = INVENTORY_SLOT_GAP
        for i in range(6):
            inv_y = inv_start_y + i * (inv_slot_height + inv_slot_gap)
            inv_rect = pygame.Rect(panel_left + UI_PADDING, inv_y, PANEL_WIDTH - 2 * UI_PADDING, inv_slot_height)
            if inv_rect.collidepoint(mx, my):
                self.use_inventory_slot(i + 1, ui_state, state)
                return

    def handle_map_click(self, mx, my, ui_state, state):
        gx = mx // CELL_SIZE
        gy = my // CELL_SIZE
        skills = state.get("player", {}).get("skills", [])

        if ui_state.get("selected_skill") is not None:
            slot = ui_state["selected_skill"]
            if 1 <= slot <= len(skills):
                skill = skills[slot - 1]
                payload = {"skill_id": skill.get("id"), "target_x": gx, "target_y": gy}
                self.send_action("action/use_skill", payload, ui_state, state)
            else:
                ui_state["message"] = "Skill slot empty"
            ui_state["selected_skill"] = None
            return

        mob_id = self.find_mob_id_at(state.get("mobs", []), gx, gy)
        if mob_id is not None:
            if self.is_adjacent_to_player(state.get("player", {}), gx, gy):
                self.send_action("attack", {"mob_id": mob_id}, ui_state, state)
            else:
                ui_state["message"] = "Mob too far to attack"
            return

        ui_state["message"] = "Use arrows to move, select a skill or item"

    def select_skill(self, n, ui_state):
        ui_state["selected_skill"] = n
        ui_state["message"] = f"Skill {n} selected"

    def use_inventory_slot(self, slot, ui_state, state):
        inv = state.get("player", {}).get("inventory", [])
        if 0 < slot <= len(inv):
            item = inv[slot - 1]
            item_id = item.get("id")
            if item_id is not None:
                self.send_action("action/use_item", {"item_id": item_id}, ui_state, state)
                return
        ui_state["message"] = "Empty inventory slot"

    def is_adjacent_to_player(self, player, x, y):
        pos = player.get("position")
        if isinstance(pos, dict):
            px, py = pos.get("x", 0), pos.get("y", 0)
        else:
            px, py = pos
        return abs(px - x) + abs(py - y) == 1

    def find_mob_id_at(self, mobs, x, y):
        for mob in mobs:
            pos = mob.get("position")
            if isinstance(pos, dict):
                if pos.get("x") == x and pos.get("y") == y:
                    return mob.get("id")
            else:
                if pos[0] == x and pos[1] == y:
                    return mob.get("id")
        return None

    def send_action(self, endpoint, payload, ui_state, state):
        url = f"{self.base_url}/{endpoint}"
        try:
            ui_state.setdefault("action_log", []).append(f"-> {endpoint} {payload}")
            r = requests.post(url, json=payload, timeout=20)
            if r.status_code == 200:
                data = r.json()
                self.game_ui.create_effects_for_action(endpoint, payload, data)
                self.game_ui.check_boss_defeat(data)
                if endpoint == "end_turn":
                    mob_actions = data.get("mob_actions", [])
                    if mob_actions:
                        self.game_ui.animate_mob_actions(mob_actions)
                    else:
                        self.game_ui.refresh_state()
                else:
                    self.game_ui.refresh_state()
                    ui_state["message"] = data.get("message", "Action OK")
                    ui_state.setdefault("action_log", []).append(f"<- {data.get('message','ok')}")
            else:
                try:
                    error = r.json().get("detail", r.text)
                except Exception:
                    error = r.text
                ui_state["message"] = f"Error: {error}"
                ui_state.setdefault("action_log", []).append(f"! {error}")
        except Exception as e:
            ui_state["message"] = f"Connection failed: {e}"
            ui_state.setdefault("action_log", []).append(f"! Connection failed: {e}")