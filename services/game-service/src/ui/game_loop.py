import time
import threading
import requests
import pygame

from src.ui.renderer import Renderer
from src.ui.input_handler import InputHandler
from src.ui.constants import *


class GameUI:
    def __init__(self):
        self.renderer = Renderer()
        self.input_handler = InputHandler(self)
        self.state = {}
        self.ui_state = {"selected_skill": None, "message": "Connecting...", "action_log": []}
        self.running = False
        self.stop_refresh = False
        self.state_url = GAME_SERVICE_URL + "/state"
        self.state_lock = threading.Lock()
        self.animation_lock = threading.Lock()
        self.pending_state = None

    def load_initial_state(self):
        try:
            r = requests.get(self.state_url, timeout=2)
            if r.status_code == 200:
                self.state = r.json()
                self.ui_state["message"] = "State loaded"
                return
            self.ui_state["message"] = f"State failed: {r.status_code}"
        except Exception as e:
            self.ui_state["message"] = f"Could not load state: {e}"

        self.state = {
            "map": {"width": GRID_WIDTH, "height": GRID_HEIGHT,
                    "walls": [[False] * GRID_WIDTH for _ in range(GRID_HEIGHT)]},
            "player": {"position": {"x": 1, "y": 1}, "hp": 10, "max_hp": 10, "fury": 0, "max_fury": 10, "sin": 0,
                       "skills": [], "inventory": []},
            "mobs": [],
            "items": []
        }

    def start_auto_refresh(self, interval=0.35):
        def loop():
            while not self.stop_refresh and self.running:
                self.refresh_state()
                time.sleep(interval)

        t = threading.Thread(target=loop, daemon=True)
        t.start()

    def refresh_state(self):
        if not self.running:
            return
        try:
            r = requests.get(self.state_url, timeout=2)
            if r.status_code == 200:
                with self.state_lock:
                    if self.pending_state is not None:
                        self.state = self.pending_state
                        self.pending_state = None
                    else:
                        self.state = r.json()
        except Exception as e:
            self.ui_state["message"] = f"State refresh failed: {e}"

    def animate_mob_actions(self, actions):
        """Анимирует действия мобов и обновляет состояние"""
        with self.animation_lock:
            temp_state = self.state.copy()
            temp_mobs = {m.get('id'): m.copy() for m in temp_state.get('mobs', []) if m}

            for act in actions:
                if not self.running:
                    return

                if act.get("action") == "move":
                    mob_id = act["mob_id"]
                    from_pos = act["from"]
                    to_pos = act["to"]

                    mob = None
                    for m in temp_state.get('mobs', []):
                        if m.get('id') == mob_id:
                            mob = m
                            break

                    if mob is None:
                        continue

                    steps = 8
                    for step in range(steps + 1):
                        for event in pygame.event.get():
                            if event.type == pygame.QUIT:
                                self.running = False
                                return

                        t = step / steps
                        rx = from_pos["x"] + (to_pos["x"] - from_pos["x"]) * t
                        ry = from_pos["y"] + (to_pos["y"] - from_pos["y"]) * t

                        mob["render_pos"] = (rx, ry)
                        self.renderer.render(temp_state, self.ui_state)
                        pygame.time.wait(40)

                    if "render_pos" in mob:
                        del mob["render_pos"]
                    mob["position"] = {"x": to_pos["x"], "y": to_pos["y"]}
                    self.ui_state.setdefault("action_log", []).append(
                        f"Enemy {mob_id} moved to {to_pos['x']},{to_pos['y']}")

                elif act.get("action") == "attack":
                    if not self.running:
                        return
                    self.ui_state.setdefault("action_log", []).append(
                        f"Enemy {act.get('mob_id')} attacked player for {act.get('damage')} damage")
                    if 'player_hp' in act:
                        temp_state['player']['hp'] = act['player_hp']
                    pygame.time.wait(100)
                else:
                    if not self.running:
                        return
                    self.ui_state.setdefault("action_log", []).append(
                        f"Enemy {act.get('mob_id')} performed {act.get('action')}")

            try:
                r = requests.get(self.state_url, timeout=2)
                if r.status_code == 200:
                    with self.state_lock:
                        self.state = r.json()
                else:
                    with self.state_lock:
                        self.state = temp_state
            except Exception:
                with self.state_lock:
                    self.state = temp_state

            pygame.event.clear()
            time.sleep(0.05)

    def run(self):
        self.running = True
        self.stop_refresh = False
        self.load_initial_state()
        self.start_auto_refresh()

        try:
            while self.running:
                for event in pygame.event.get():
                    if event.type == pygame.QUIT:
                        self.stop_refresh = True
                        self.running = False
                        break
                    else:
                        self.input_handler.handle_event(event, self.ui_state, self.state)
                self.renderer.render(self.state, self.ui_state)
        except Exception as e:
            print("UI loop error:", e)
        finally:
            self.stop_refresh = True
            self.renderer.quit()
            pygame.quit()


if __name__ == "__main__":
    ui = GameUI()
    ui.run()