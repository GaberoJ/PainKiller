from typing import Dict, List, Tuple


class GameState:
    def __init__(self):
        self.width = 10
        self.height = 10
        self.player = {
            "hp": 100,
            "max_hp": 100,
            "position": {"x": 0, "y": 0},
            "inventory": [{"id": 1, "name": "health_potion"}],
        }
        self.rooms = [{"x": 0, "y": 0, "w": 4, "h": 4}]
        self.mobs = {1: {"id": 1, "type": "goblin", "hp": 30, "pos": {"x": 5, "y": 5}}}
        self.items = {1: {"id": 1, "name": "potion", "pos": {"x": 2, "y": 2}}}

    def get_player(self):
        return self.player

    def get_map(self):
        return {
            "width": self.width,
            "height": self.height,
            "rooms": self.rooms,
            "mobs": list(self.mobs.values()),
            "items": list(self.items.values()),
        }

    def move_player(self, direction: str):
        dx, dy = 0, 0
        if direction == "up":
            dy = -1
        elif direction == "down":
            dy = 1
        elif direction == "left":
            dx = -1
        elif direction == "right":
            dx = 1
        else:
            raise ValueError("invalid direction")
        self.player["position"]["x"] = max(0, min(self.width - 1, self.player["position"]["x"] + dx))
        self.player["position"]["y"] = max(0, min(self.height - 1, self.player["position"]["y"] + dy))
        return {"position": self.player["position"], "message": "moved"}

    def attack_mob(self, mob_id: int):
        if mob_id not in self.mobs:
            raise KeyError("mob not found")
        mob = self.mobs[mob_id]
        damage = 10
        mob["hp"] = max(0, mob["hp"] - damage)
        result = {"mob_id": mob_id, "damage": damage, "mob_hp": mob["hp"]}
        if mob["hp"] == 0:
            result["message"] = "mob died"
        return result

    def pick_item(self, item_id: int):
        if item_id not in self.items:
            raise KeyError("item not found")
        item = self.items.pop(item_id)
        self.player["inventory"].append({"id": item["id"], "name": item["name"]})
        return {"inventory": self.player["inventory"]}


state = GameState()
