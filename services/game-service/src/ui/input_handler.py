import pygame
import requests
from constants import *


class InputHandler:
    def __init__(self):
        self.base_url = GAME_SERVICE_URL

    def handle_event(self, event, ui_state, state):
        if event.type == pygame.KEYDOWN:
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

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            mx, my = event.pos
            if mx >= MAP_PIXEL_WIDTH:
                self.handle_panel_click(mx, my, ui_state, state)
            else:
                self.handle_map_click(mx, my, ui_state, state)

    def handle_panel_click(self, mx: int, my: int, ui_state: dict, state: dict):
        panel_left = MAP_PIXEL_WIDTH
        skill_area_top = PORTRAIT_SIZE + UI_PADDING * 2 + 44
        if my >= skill_area_top and my <= skill_area_top + SKILL_SLOT_SIZE:
            for i in range(4):
                rect = pygame.Rect(panel_left + UI_PADDING + i * (SKILL_SLOT_SIZE + SKILL_GAP), skill_area_top, SKILL_SLOT_SIZE, SKILL_SLOT_SIZE)
                if rect.collidepoint(mx, my):
                    self.select_skill(i + 1, ui_state)
                    return

        inv_top = skill_area_top + SKILL_SLOT_SIZE + 84
        if my >= inv_top and my <= inv_top + INVENTORY_SLOT_SIZE:
            for i in range(6):
                rect = pygame.Rect(panel_left + UI_PADDING + i * (INVENTORY_SLOT_SIZE + INVENTORY_GAP), inv_top, INVENTORY_SLOT_SIZE, INVENTORY_SLOT_SIZE)
                if rect.collidepoint(mx, my):
                    self.use_inventory_slot(i + 1, ui_state, state)
                    return

    def handle_map_click(self, mx: int, my: int, ui_state: dict, state: dict):
        gx = mx // CELL_SIZE
        gy = my // CELL_SIZE
        skills = state.get("player", {}).get("skills", [])

        if ui_state.get("selected_skill"):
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

    def select_skill(self, n: int, ui_state: dict):
        ui_state["selected_skill"] = n
        ui_state["message"] = f"Skill {n} selected"

    def use_inventory_slot(self, slot: int, ui_state: dict, state: dict):
        inv = state.get("player", {}).get("inventory", [])
        if 0 < slot <= len(inv):
            item = inv[slot - 1]
            item_id = item.get("id")
            if item_id is not None:
                self.send_action("action/use_item", {"item_id": item_id}, ui_state, state)
                return
        ui_state["message"] = "Empty inventory slot"

    def is_adjacent_to_player(self, player: dict, x: int, y: int) -> bool:
        pos = player.get("position")
        if isinstance(pos, dict):
            px, py = pos.get("x", 0), pos.get("y", 0)
        else:
            px, py = pos
        return abs(px - x) + abs(py - y) == 1

    def find_mob_id_at(self, mobs: list, x: int, y: int):
        for mob in mobs:
            pos = mob.get("position")
            if isinstance(pos, dict):
                if pos.get("x") == x and pos.get("y") == y:
                    return mob.get("id")
            else:
                if pos[0] == x and pos[1] == y:
                    return mob.get("id")
        return None

    def send_action(self, endpoint: str, payload: dict, ui_state: dict, state: dict | None = None):
        """POST action and immediately refresh state to reduce perceived lag.

        If `state` dict is provided, it will be updated in-place with the new /state response.
        """
        url = f"{self.base_url}/{endpoint}"
        try:
            # log outgoing action
            ui_state.setdefault('action_log', []).append(f"-> {endpoint} {payload}")
            r = requests.post(url, json=payload, timeout=3)
            if r.status_code == 200:
                # attempt to fetch latest state immediately
                try:
                    s = requests.get(f"{self.base_url}/state", timeout=2)
                    if s.status_code == 200:
                        if state is not None:
                            state.clear()
                            state.update(s.json())
                        ui_state["message"] = r.json().get("message", "Action OK")
                        ui_state.setdefault('action_log', []).append(f"<- {r.json().get('message','ok')}")
                        return
                except Exception:
                    pass
                ui_state["message"] = r.json().get("message", "Action successful")
                ui_state.setdefault('action_log', []).append(f"<- {r.json().get('message','success')}")
            else:
                try:
                    error = r.json().get("detail", r.text)
                except Exception:
                    error = r.text
                ui_state["message"] = f"Error: {error}"
                ui_state.setdefault('action_log', []).append(f"! {error}")
        except Exception as e:
            ui_state["message"] = f"Connection failed: {e}"
            ui_state.setdefault('action_log', []).append(f"! Connection failed: {e}")
