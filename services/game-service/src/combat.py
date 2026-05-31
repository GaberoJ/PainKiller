import random
from typing import Dict, Any, List, Tuple
from state import GameState, Mob, Player
from enemy_logic import basic_mob_action
from llm_mob import llm_mob_action


class CombatSystem:
    """Содержит статические методы для расчётов урона и эффектов."""

    @staticmethod
    def calculate_base_damage() -> int:
        """Базовый урон от атаки: случайное число от 5 до 10."""
        return random.randint(5, 10)

    @staticmethod
    def apply_damage_with_sin(damage: int, sin: int, is_dealing: bool = True) -> int:
        """
        Применяет модификатор греха.
        is_dealing=True: наносимый урон (увеличивается на +10% за единицу греха)
        is_dealing=False: получаемый урон (увеличивается на +5% за единицу греха)
        """
        if is_dealing:
            multiplier = 1 + (sin * 0.1)
        else:
            multiplier = 1 + (sin * 0.05)
        return int(damage * multiplier)

    @staticmethod
    def get_affected_positions(center: Tuple[int, int], pattern: str) -> List[Tuple[int, int]]:
        """
        Возвращает список координат (x, y), поражённых скиллом с заданным паттерном.
        Поддерживаются: "single", "line_3", "circle_2", "cross_3", "3x3".
        """
        cx, cy = center
        positions = []
        if pattern == "single":
            positions.append((cx, cy))
        elif pattern == "line_3":
            for dx in [-1, 0, 1]:
                positions.append((cx + dx, cy))
        elif pattern == "circle_2":
            for dx in range(-2, 3):
                for dy in range(-2, 3):
                    if abs(dx) + abs(dy) <= 2:
                        positions.append((cx + dx, cy + dy))
        elif pattern == "cross_3":
            for d in range(-3, 4):
                positions.append((cx + d, cy))
                positions.append((cx, cy + d))
        elif pattern == "3x3":
            for dx in range(-1, 2):
                for dy in range(-1, 2):
                    positions.append((cx + dx, cy + dy))
        return [(x, y) for x, y in positions if 0 <= x < 20 and 0 <= y < 20]


def attack_mob(self: GameState, mob_id: int) -> Dict[str, Any]:
    """Базовая атака игрока по мобу."""
    if mob_id not in self.mobs:
        return {"error": "mob not found"}
    mob = self.mobs[mob_id]
    px, py = self.player.position
    mx, my = mob.position
    if abs(px - mx) + abs(py - my) != 1:
        return {"error": "mob not adjacent"}
    base_damage = CombatSystem.calculate_base_damage()
    final_damage = CombatSystem.apply_damage_with_sin(base_damage, self.player.sin, is_dealing=True)
    actual_damage = mob.take_damage(final_damage)
    result = {
        "damage": actual_damage,
        "mob_hp": mob.hp,
        "message": f"Hit {mob.type} for {actual_damage} damage"
    }
    if mob.hp <= 0:
        self.remove_mob(mob_id)
        self.player.add_sin(1)
        self.player.add_fury(1)
        result["mob_killed"] = True
        result["message"] += f", {mob.type} died. Sin +1, Fury +1."
    else:
        result["mob_killed"] = False
    return result


def move_player(self: GameState, direction: str) -> Dict[str, Any]:
    """Перемещает игрока или атакует врага на клетке."""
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
        return {"error": "invalid direction"}
    nx = self.player.position[0] + dx
    ny = self.player.position[1] + dy
    if not self.map.is_walkable(nx, ny):
        return {"error": "blocked by wall or out of bounds"}
    mob = self.get_mob_at(nx, ny)
    if mob:
        return self.attack_mob(mob.id)
    self.player.position = (nx, ny)
    item = self.get_item_at(nx, ny)
    if item:
        self.player.inventory.append(item)
        self.remove_item(item.id)
        return {"position": {"x": nx, "y": ny}, "message": f"Moved and picked up {item.name}"}
    return {"position": {"x": nx, "y": ny}, "message": "moved"}


def defend(self: GameState) -> Dict[str, Any]:
    """Увеличивает броню игрока на 2."""
    self.player.armor += 2
    return {"armor_gained": 2, "new_armor": self.player.armor, "message": "Bracing for impact!"}


def skip_turn(self: GameState) -> Dict[str, Any]:
    """Пропустить ход: восстановить 2 HP."""
    heal = min(2, self.player.max_hp - self.player.hp)
    self.player.hp += heal
    return {"hp_recovered": heal, "new_hp": self.player.hp, "message": "Catching breath..."}


def use_item(self: GameState, item_id: int) -> Dict[str, Any]:
    """Использовать предмет из инвентаря."""
    item = next((i for i in self.player.inventory if i.id == item_id), None)
    if not item:
        return {"error": "item not found"}
    self.player.inventory.remove(item)
    if item.type == "health_potion":
        heal = min(item.value, self.player.max_hp - self.player.hp)
        self.player.hp += heal
        return {"effect": "heal", "amount": heal, "message": f"Used {item.name}, restored {heal} HP"}
    elif item.type == "sin_potion":
        self.player.reduce_sin(item.value)
        return {"effect": "sin_reduction", "amount": item.value, "message": f"Used {item.name}, sin reduced by {item.value}"}
    elif item.type == "grenade":
        damage = item.value
        affected_mobs = []
        for mob in list(self.mobs.values()):
            mx, my = mob.position
            px, py = self.player.position
            if abs(mx - px) + abs(my - py) <= 2:
                mob.take_damage(damage)
                affected_mobs.append({"mob_id": mob.id, "damage": damage, "mob_hp": mob.hp})
                if mob.hp <= 0:
                    self.remove_mob(mob.id)
                    self.player.add_sin(1)
                    self.player.add_fury(1)
        return {"effect": "grenade", "affected_mobs": affected_mobs, "message": "Grenade explodes!"}
    else:
        return {"error": f"unknown item type: {item.type}"}


def use_skill(self: GameState, skill_id: int, target_x: int, target_y: int) -> Dict[str, Any]:
    """Использовать скилл игрока."""
    skill = next((s for s in self.player.skills if s.id == skill_id), None)
    if not skill:
        return {"error": "skill not found"}
    if skill.current_cooldown > 0:
        return {"error": f"skill on cooldown ({skill.current_cooldown} turns left)"}
    if not self.player.spend_fury(skill.fury_cost):
        return {"error": f"not enough fury (need {skill.fury_cost})"}
    positions = CombatSystem.get_affected_positions((target_x, target_y), skill.aoe_pattern)
    affected_mobs = []
    for x, y in positions:
        mob = self.get_mob_at(x, y)
        if mob:
            final_damage = CombatSystem.apply_damage_with_sin(skill.damage, self.player.sin, is_dealing=True)
            actual = mob.take_damage(final_damage)
            affected_mobs.append({"mob_id": mob.id, "damage": actual, "mob_hp": mob.hp})
            if mob.hp <= 0:
                self.remove_mob(mob.id)
                self.player.add_sin(1)
                self.player.add_fury(1)
    skill.current_cooldown = skill.cooldown
    return {
        "skill_id": skill_id,
        "affected_mobs": affected_mobs,
        "fury_spent": skill.fury_cost,
        "message": f"Used {skill.name} on {len(affected_mobs)} enemies"
    }


def reset_armor(self: GameState):
    """Сбрасывает броню игрока после ходов врагов."""
    if self.player:
        self.player.armor = 0


def process_mob_turns(self: GameState) -> Dict[str, Any]:
    """Обрабатывает ходы всех живых мобов."""
    self.reset_armor()
    actions = []
    for mob in list(self.mobs.values()):
        if mob.ai_type == "basic":
            action = basic_mob_action(mob, self.player, self)
        else:
            action = llm_mob_action(mob, self.player, self)
        if action["type"] == "attack":
            damage = CombatSystem.apply_damage_with_sin(mob.attack_damage, self.player.sin, is_dealing=False)
            self.player.take_damage(damage)
            actions.append({"mob_id": mob.id, "action": "attack", "damage": damage, "player_hp": self.player.hp})
        elif action["type"] == "move":
            self.mobs[mob.id].position = action["new_position"]
            actions.append({"mob_id": mob.id, "action": "move", "new_position": action["new_position"]})
    return {"actions": actions}


GameState.attack_mob = attack_mob
GameState.move_player = move_player
GameState.defend = defend
GameState.skip_turn = skip_turn
GameState.use_item = use_item
GameState.use_skill = use_skill
GameState.reset_armor = reset_armor
GameState.process_mob_turns = process_mob_turns