import sys
import time
import threading
import requests
import pygame
from input_handler import InputHandler
from renderer import Renderer
from constants import *


class GameUI:
    def __init__(self):
        self.renderer = Renderer()
        self.input_handler = InputHandler()
        self.state = {}
        self.ui_state = {"selected_skill": None, "message": "Connecting...", "action_log": []}
        self.running = False
        self.state_url = GAME_SERVICE_URL + "/state"
        self.state_lock = threading.Lock()
        self.pending_moves = []
        self.next_state = None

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
            "map": {"width": GRID_WIDTH, "height": GRID_HEIGHT, "walls": [[False] * GRID_WIDTH for _ in range(GRID_HEIGHT)]},
            "player": {"position": {"x": 1, "y": 1}, "hp": 10, "max_hp": 10, "fury": 0, "max_fury": 10, "sin": 0, "skills": [], "inventory": []},
            "mobs": [],
            "items": []
        }

    def refresh_state(self):
        try:
            r = requests.get(self.state_url, timeout=2)
            if r.status_code == 200:
                new_state = r.json()
                # compute mob movement diffs to animate sequentially
                try:
                    old_mobs = {m.get('id'): m for m in self.state.get('mobs', [])}
                    moves = []
                    for nm in new_state.get('mobs', []):
                        mid = nm.get('id')
                        if mid in old_mobs:
                            old = old_mobs[mid].get('position')
                            newp = nm.get('position')
                            if old != newp:
                                moves.append((mid, old, newp))
                    if moves:
                        # queue moves to play in main thread
                        with self.state_lock:
                            self.pending_moves = moves
                            self.next_state = new_state
                            self.ui_state['message'] = 'Enemy actions pending...'
                    else:
                        with self.state_lock:
                            self.state = new_state
                except Exception:
                    with self.state_lock:
                        self.state = new_state
        except Exception as e:
            self.ui_state["message"] = f"State refresh failed: {e}"

    def start_auto_refresh(self, interval=0.35):
        def loop():
            while self.running:
                self.refresh_state()
                time.sleep(interval)

        t = threading.Thread(target=loop, daemon=True)
        t.start()

    def run(self):
        self.running = True
        self.load_initial_state()
        self.start_auto_refresh()

        try:
            while self.running:
                for event in pygame.event.get():
                    if event.type == pygame.QUIT:
                        self.running = False
                    else:
                        self.input_handler.handle_event(event, self.ui_state, self.state)
                # If there are pending enemy moves, play them sequentially here
                if self.pending_moves:
                    with self.state_lock:
                        moves = list(self.pending_moves)
                        self.pending_moves = []
                    for (mid, oldp, newp) in moves:
                        # find mob in current state and animate from old -> new
                        mob = next((m for m in self.state.get('mobs', []) if m.get('id') == mid), None)
                        if mob is None:
                            continue
                        # normalize positions to tuples
                        if isinstance(oldp, dict):
                            ox, oy = oldp.get('x', 0), oldp.get('y', 0)
                        else:
                            ox, oy = oldp
                        if isinstance(newp, dict):
                            nx, ny = newp.get('x', 0), newp.get('y', 0)
                        else:
                            nx, ny = newp
                        # Animation parameters: adjust steps and delay for quicker/slower animation
                        steps = 6  # Number of frames for animation (fewer = faster)
                        delay = 0.04  # Seconds between frames
                        for s in range(1, steps + 1):
                            t = s / steps
                            rx = ox + (nx - ox) * t
                            ry = oy + (ny - oy) * t
                            mob['render_pos'] = (rx, ry)
                            self.renderer.render(self.state, self.ui_state)
                            # short pause for visible sequential play
                            time.sleep(delay)
                        # finalize mob position
                        mob['position'] = {'x': nx, 'y': ny}
                        if 'render_pos' in mob:
                            del mob['render_pos']
                        # append to action log
                        self.ui_state.setdefault('action_log', []).append(f"Enemy {mob.get('name', mid)} moved to {nx},{ny}")
                    # after playing moves, if a next_state was prepared, apply it
                    with self.state_lock:
                        if self.next_state:
                            self.state = self.next_state
                            self.next_state = None

                self.renderer.render(self.state, self.ui_state)
        except Exception as e:
            print("UI loop error:", e)
        finally:
            self.renderer.quit()


if __name__ == "__main__":
    ui = GameUI()
    ui.run()
