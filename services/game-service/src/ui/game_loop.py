import json
import time
import threading
import requests
import pygame

from .renderer import Renderer
from .input_handler import InputHandler
from .constants import *


DEFAULT_STATE = {
    "map": {"width": GRID_WIDTH, "height": GRID_HEIGHT, "walls": None},
    "player": {
        "position": [1, 1],
        "hp": 30,
        "max_hp": 30,
        "fury": 0,
        "max_fury": 10,
        "sin": 0,
        "skills": [
            {"name": "Slash", "fury_cost": 0},
            {"name": "Heavy", "fury_cost": 3},
            {"name": "Burn", "fury_cost": 2},
            {"name": "Heal", "fury_cost": 4},
        ],
        "inventory": [{"name": "Potion"}, {"name": "Bomb"}],
    },
    "mobs": [
        {"id": 1, "position": [5, 3], "hp": 8, "max_hp": 8},
        {"id": 2, "position": [8, 6], "hp": 12, "max_hp": 12},
    ],
    "items": [],
}


class GameUI:
    def __init__(self, base_url: str = "http://localhost:8000"):
        self.renderer = Renderer()
        self.input = InputHandler(base_url)
        self.state = DEFAULT_STATE.copy()
        self.base_url = base_url
        self.running = True

        # try to fetch real state once at start
        try:
            r = requests.get(self.base_url + "/state", timeout=1.5)
            if r.status_code == 200:
                self.state = r.json()
        except Exception:
            # offline: continue with DEFAULT_STATE
            pass

    def _on_state_updated(self, new_state):
        if isinstance(new_state, dict):
            self.state = new_state

    def run(self):
        while self.running:
            events = pygame.event.get()
            cont = self.input.handle_events(events, self.state, self._on_state_updated)
            if not cont:
                self.running = False
                break

            # Render current state
            self.renderer.render(self.state)

        pygame.quit()


def main():
    ui = GameUI()
    ui.run()


if __name__ == '__main__':
    main()
