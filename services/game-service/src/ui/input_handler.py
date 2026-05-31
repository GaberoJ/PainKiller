import requests
import pygame
from .constants import *


class InputHandler:
    def __init__(self, base_url: str = "http://localhost:8000"):
        self.base_url = base_url.rstrip("/")
        self.selected_skill = None

    def handle_events(self, events, state, on_state_updated):
        for ev in events:
            if ev.type == pygame.QUIT:
                return False
            if ev.type == pygame.KEYDOWN:
                if ev.key in (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4):
                    idx = {pygame.K_1: 0, pygame.K_2: 1, pygame.K_3: 2, pygame.K_4: 3}[ev.key]
                    self._select_skill_by_index(state, idx)
                # Movement
                elif ev.key == pygame.K_UP:
                    self._send_action({"action":"move","dir":"up"}, on_state_updated)
                elif ev.key == pygame.K_DOWN:
                    self._send_action({"action":"move","dir":"down"}, on_state_updated)
                elif ev.key == pygame.K_LEFT:
                    self._send_action({"action":"move","dir":"left"}, on_state_updated)
                elif ev.key == pygame.K_RIGHT:
                    self._send_action({"action":"move","dir":"right"}, on_state_updated)

            if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                mx, my = ev.pos
                # If click inside map, attempt action (use skill or attack)
                if my < MAP_PIXEL_HEIGHT:
                    cell_x = mx // CELL_SIZE
                    cell_y = my // CELL_SIZE
                    if self.selected_skill is not None:
                        payload = {"skill_index": self.selected_skill, "target": [cell_x, cell_y]}
                        self._post_json("/action/use_skill", payload, on_state_updated)
                        self.selected_skill = None
                    else:
                        # default: attack / move depending on adjacency
                        payload = {"target": [cell_x, cell_y]}
                        self._post_json("/action/attack", payload, on_state_updated)

        return True

    def _select_skill_by_index(self, state, idx: int):
        skills = state.get('player', {}).get('skills', [])
        if idx < len(skills):
            self.selected_skill = idx

    def _send_action(self, action_payload: dict, on_state_updated):
        # wrapper for move/defend/skip
        if action_payload.get('action') == 'move':
            self._post_json('/action/move', {'dir': action_payload.get('dir')}, on_state_updated)

    def _post_json(self, path, payload, on_state_updated):
        url = self.base_url + path
        try:
            r = requests.post(url, json=payload, timeout=1.5)
            if r.status_code == 200:
                on_state_updated(r.json())
            else:
                # ignore errors; caller may use fallback
                pass
        except Exception:
            # offline or unreachable: do nothing here; UI uses mock state
            pass
