from typing import List, Dict, Any, Tuple, Optional
from dataclasses import dataclass, field
import random



@dataclass
class Item:
    id: int
    name: str
    type: str
    value: int
    position: Tuple[int, int]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "type": self.type,
            "value": self.value,
            "position": {"x": self.position[0], "y": self.position[1]}
        }

@dataclass
class Door:
    id: int
    name: str
    position: Tuple[int, int]
    is_open: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "is_open": self.is_open,
            "position": {"x": self.position[0], "y": self.position[1]}
        }

@dataclass
class Skill:
    id: int
    name: str
    description: str
    fury_cost: int
    cooldown: int
    current_cooldown: int = 0
    damage: int = 0
    aoe_pattern: str = "single"
    range: int = 1

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "fury_cost": self.fury_cost,
            "cooldown": self.cooldown,
            "current_cooldown": self.current_cooldown,
            "damage": self.damage,
            "aoe_pattern": self.aoe_pattern,
            "range": self.range
        }

    def decrease_cooldown(self):
        if self.current_cooldown > 0:
            self.current_cooldown -= 1


@dataclass
class Mob:
    id: int
    type: str
    hp: int
    max_hp: int
    position: Tuple[int, int]
    attack_damage: int
    armor: int = 0
    ai_type: str = "basic"
    ap: int = 3
    max_ap: int = 3
    confused: bool = False
    lifetime: int = -1

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "type": self.type,
            "hp": self.hp,
            "max_hp": self.max_hp,
            "position": {"x": self.position[0], "y": self.position[1]},
            "attack_damage": self.attack_damage,
            "armor": self.armor,
            "ai_type": self.ai_type,
            "ap": self.ap,
            "max_ap": self.max_ap
        }

    def take_damage(self, damage: int) -> int:
        actual_damage = max(1, damage - self.armor)
        self.hp = max(0, self.hp - actual_damage)
        return actual_damage


@dataclass
class Player:
    hp: int
    max_hp: int
    position: Tuple[int, int]
    inventory: List[Item] = field(default_factory=list)
    skills: List[Skill] = field(default_factory=list)
    fury: int = 5
    max_fury: int = 10
    sin: int = 0
    armor: int = 0
    ap: int = 5
    max_ap: int = 5
    souls: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "hp": self.hp,
            "max_hp": self.max_hp,
            "position": {"x": self.position[0], "y": self.position[1]},
            "inventory": [item.to_dict() for item in self.inventory],
            "skills": [skill.to_dict() for skill in self.skills],
            "fury": self.fury,
            "max_fury": self.max_fury,
            "sin": self.sin,
            "armor": self.armor,
            "ap": self.ap,
            "max_ap": self.max_ap,
            "souls": self.souls
        }

    def take_damage(self, damage: int) -> int:
        actual_damage = max(1, damage - self.armor)
        self.hp = max(0, self.hp - actual_damage)
        return actual_damage

    def add_fury(self, amount: int):
        self.fury = min(self.max_fury, self.fury + amount)

    def spend_fury(self, amount: int) -> bool:
        if self.fury >= amount:
            self.fury -= amount
            return True
        return False

    def add_sin(self, amount: int = 1):
        self.sin += amount

    def reduce_sin(self, amount: int):
        self.sin = max(0, self.sin - amount)

    def spend_ap(self, amount: int = 1) -> bool:
        if self.ap >= amount:
            self.ap -= amount
            return True
        return False

    def reset_ap(self):
        self.ap = self.max_ap


@dataclass
class Map:
    width: int
    height: int
    walls: List[List[bool]]
    doors: List[Door] = field(default_factory=list)

    def is_walkable(self, x: int, y: int) -> bool:
        if not (0 <= x < self.width and 0 <= y < self.height and not self.walls[y][x]):
            return False
            
        if hasattr(self, 'doors') and self.doors:
            for door in self.doors:
                if door.position == (x, y) and not door.is_open:
                    return False
                    
        return True


class CombatSystem:
    @staticmethod
    def calculate_base_damage() -> int:
        return random.randint(5, 10)

    @staticmethod
    def apply_damage_with_sin(damage: int, sin: int, is_dealing: bool = True) -> int:
        if is_dealing:
            multiplier = 1 + (sin * 0.1)
        else:
            multiplier = 1 + (sin * 0.05)
        return int(damage * multiplier)

    @staticmethod
    def get_affected_positions(center: Tuple[int, int], pattern: str, width: int = 20, height: int = 20) -> List[Tuple[int, int]]:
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
        elif pattern == "line_4":
            for dx in range(-2, 3):
                positions.append((cx + dx, cy))
        return [(x, y) for x, y in positions if 0 <= x < width and 0 <= y < height]


class GameState:
    def __init__(self, width: int = 20, height: int = 20):
        self.width = width
        self.height = height
        self.map: Optional[Map] = None
        self.player: Optional[Player] = None
        self.mobs: Dict[int, Mob] = {}
        self.items: Dict[int, Item] = {}
        self.turn_count: int = 0
        self.game_over: bool = False
        self.victory: bool = False
        self.current_level: int = 1
        self.current_room: int = 1

    def add_skill(self, skill: Skill):
        """Добавляет скилл игроку. Если скиллов 4, заменяет самый старый (FIFO)."""
        for s in self.player.skills:
            if s.id == skill.id:
                return False

        if len(self.player.skills) < 4:
            self.player.skills.append(skill)
            return True

        removed_skill = self.player.skills.pop(0)
        self.player.skills.append(skill)
        return True

    def to_dict(self) -> Dict[str, Any]:
        return {
            "turn": self.turn_count,
            "game_over": self.game_over,
            "victory": self.victory,
            "current_level": self.current_level,
            "current_room": self.current_room,
            "door_open": len(self.mobs) == 0,
            "player": self.player.to_dict() if self.player else None,
            "map": {
                "width": self.map.width,
                "height": self.map.height,
                "walls": self.map.walls,
                "doors": [door.to_dict() for door in self.map.doors]
            } if self.map else None,
            "mobs": [mob.to_dict() for mob in self.mobs.values()],
            "items": [item.to_dict() for item in self.items.values()]
        }

    def get_mob_at(self, x: int, y: int) -> Optional[Mob]:
        for mob in self.mobs.values():
            if mob.position == (x, y):
                return mob
        return None

    def get_item_at(self, x: int, y: int) -> Optional[Item]:
        for item in self.items.values():
            if item.position == (x, y):
                return item
        return None

    def remove_mob(self, mob_id: int):
        if mob_id in self.mobs:
            del self.mobs[mob_id]

    def remove_item(self, item_id: int):
        if item_id in self.items:
            del self.items[item_id]

    def advance_turn(self):
        self.turn_count += 1
        if self.player:
            for skill in self.player.skills:
                skill.decrease_cooldown()

        to_remove = []
        for mob_id, mob in self.mobs.items():
            if mob.type == "chain_spirit_minion" and mob.lifetime > 0:
                mob.lifetime -= 1
                if mob.lifetime <= 0:
                    to_remove.append(mob_id)

        for mob_id in to_remove:
            del self.mobs[mob_id]

    def check_game_end(self):
        if self.player.hp <= 0:
            self.game_over = True
            return
        if not self.mobs:
            if self.current_level == 3 and self.current_room == 3:
                self.victory = True
                self.game_over = True

    def attack_mob(self, mob_id: int) -> Dict[str, Any]:
        if mob_id not in self.mobs:
            return {"error": "mob not found"}
        mob = self.mobs[mob_id]
        px, py = self.player.position
        mx, my = mob.position
        if abs(px - mx) + abs(py - my) != 1:
            return {"error": "mob not adjacent"}
        if mob.type == "statue":
            if len(self.mobs) > 1:
                return {"error": "The Statue is protected by the Boss! Defeat the Boss first."}
        if self.player.ap < 2:
            return {"error": "Need 2 AP to attack!"}
        if not self.player.spend_ap(2):
            return {"error": "Not enough AP!"}
        base_damage = CombatSystem.calculate_base_damage()
        final_damage = CombatSystem.apply_damage_with_sin(base_damage, self.player.sin, is_dealing=True)
        actual_damage = mob.take_damage(final_damage)
        result = {
            "damage": actual_damage,
            "mob_hp": mob.hp,
            "message": f"Hit {mob.type} for {actual_damage} damage"
        }

        hp_percent = self.player.hp / self.player.max_hp
        if hp_percent <= 0.75:
            if hp_percent <= 0.25:
                vamp_coefficient = 0.50
            else:
                vamp_coefficient = 0.50 - (hp_percent - 0.25) * 0.8
            
            heal_amount = int(actual_damage * vamp_coefficient)
            if heal_amount > 0:
                self.player.hp = min(self.player.max_hp, self.player.hp + heal_amount)
                result["message"] += f" [Вампиризм +{heal_amount} HP ({int(vamp_coefficient*100)}%)]"

        if mob.hp <= 0:
            self.remove_mob(mob_id)
            self.player.add_sin(1)
            self.player.add_fury(1)
            self.player.souls += 20
            result["mob_killed"] = True
            result["message"] += f", {mob.type} died. Sin +1, Fury +1."
            if mob.type == "statue":
                if self.current_level == 3 and self.current_room == 3:
                    self.victory = True
                    self.game_over = True
                    result["message"] = "You shattered the Statue! Victory!"
                else:
                    level_before = self.current_level
                    self.next_room()
                    result["boss_defeated"] = True
                    result["current_level"] = level_before
                    result["message"] = "You shattered the Statue! Descending to the next level..."
            else:
                if len(self.mobs) == 1 and "statue" in [m.type for m in self.mobs.values()]:
                    result["message"] += " Boss defeated! The Statue's shield shattered. Destroy it to progress!"
                elif len(self.mobs) == 0:
                    if self.map and hasattr(self.map, 'doors'):
                        for d in self.map.doors:
                            if d.name == "right_door":
                                d.is_open = True
                    result["message"] += " Room cleared! The gates ahead are now open."
        else:
            result["mob_killed"] = False
        return result

    def move_player(self, direction: str) -> Dict[str, Any]:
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
        if self.check_door_transition(nx, ny):
            return {"message": f"You transitioned to Room {self.current_room} of Level {self.current_level}!"}
        if not self.map.is_walkable(nx, ny):
            return {"error": "blocked by wall or out of bounds"}
        mob = self.get_mob_at(nx, ny)
        if mob:
            return self.attack_mob(mob.id)

        if not self.player.spend_ap(1):
            return {"error": "No action points left. End your turn."}

        self.player.position = (nx, ny)
        item = self.get_item_at(nx, ny)
        if item:
            self.player.inventory.append(item)
            self.remove_item(item.id)
            return {"position": {"x": nx, "y": ny}, "message": f"Moved and picked up {item.name}"}
        return {"position": {"x": nx, "y": ny}, "message": "moved"}

    def defend(self) -> Dict[str, Any]:
        if not self.player.spend_ap(1):
            return {"error": "No action points left. End your turn."}
        self.player.armor += 2
        return {"armor_gained": 2, "new_armor": self.player.armor, "message": "Bracing for impact!"}

    def skip_turn(self) -> Dict[str, Any]:
        if not self.player.spend_ap(1):
            return {"error": "No action points left. End your turn."}
        heal = min(2, self.player.max_hp - self.player.hp)
        self.player.hp += heal
        return {"hp_recovered": heal, "new_hp": self.player.hp, "message": "Catching breath..."}

    def use_item(self, item_id: int) -> Dict[str, Any]:
        if not self.player.spend_ap(1):
            return {"error": "No action points left. End your turn."}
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

    def has_line_of_sight(self, from_x: int, from_y: int, to_x: int, to_y: int) -> bool:
        """Проверяет прямую видимость между двумя точками (алгоритм Брезенхема)."""
        x0, y0 = from_x, from_y
        x1, y1 = to_x, to_y

        dx = abs(x1 - x0)
        dy = abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx - dy

        while True:
            if not self.map.is_walkable(x0, y0):
                return False

            if x0 == x1 and y0 == y1:
                return True

            e2 = 2 * err
            if e2 > -dy:
                err -= dy
                x0 += sx
            if e2 < dx:
                err += dx
                y0 += sy

    def find_path_avoiding_player(self, start: Tuple[int, int], target: Tuple[int, int]) -> Optional[Tuple[int, int]]:
        """BFS поиск пути к цели, считая игрока препятствием"""
        from collections import deque

        if start == target:
            return None

        sx, sy = start
        tx, ty = target

        directions = [(0, -1), (0, 1), (-1, 0), (1, 0)]
        dir_names = ["up", "down", "left", "right"]

        queue = deque([(sx, sy, [])])
        visited = {(sx, sy)}

        while queue:
            x, y, path = queue.popleft()

            for (dx, dy), dir_name in zip(directions, dir_names):
                nx, ny = x + dx, y + dy

                if (nx, ny) == (tx, ty):
                    if path:
                        first_step = path[0]
                    else:
                        first_step = (dx, dy)
                    for (dx2, dy2), _ in zip(directions, dir_names):
                        if (dx2, dy2) == first_step:
                            return (dx2, dy2)
                    return (dx, dy)

                if not self.map.is_walkable(nx, ny):
                    continue
                if self.get_mob_at(nx, ny) is not None:
                    continue
                if (nx, ny) == self.player.position:
                    continue

                if (nx, ny) not in visited:
                    visited.add((nx, ny))
                    new_path = path + [(dx, dy)]
                    queue.append((nx, ny, new_path))

        return None

    def use_skill(self, skill_id: int, target_x: int, target_y: int) -> Dict[str, Any]:
        skill = next((s for s in self.player.skills if s.id == skill_id), None)
        if not skill:
            return {"error": "skill not found"}
        if skill.current_cooldown > 0:
            return {"error": f"skill on cooldown ({skill.current_cooldown} turns left)"}

        px, py = self.player.position

        if skill.id == 2:
            if target_x > px:
                positions = []
                for dx in range(3):
                    x = px + dx
                    y = py
                    if 0 <= x < self.width and 0 <= y < self.height:
                        positions.append((x, y))
            elif target_x < px:
                positions = []
                for dx in range(3):
                    x = px - dx
                    y = py
                    if 0 <= x < self.width and 0 <= y < self.height:
                        positions.append((x, y))
            elif target_y > py:
                positions = []
                for dy in range(3):
                    x = px
                    y = py + dy
                    if 0 <= x < self.width and 0 <= y < self.height:
                        positions.append((x, y))
            elif target_y < py:
                positions = []
                for dy in range(3):
                    x = px
                    y = py - dy
                    if 0 <= x < self.width and 0 <= y < self.height:
                        positions.append((x, y))
            else:
                return {"error": "invalid target for Chain of Pain"}

            has_target = any(self.get_mob_at(x, y) for x, y in positions)
            if not has_target:
                return {"error": "No enemies in line"}

            if not self.player.spend_ap(1):
                return {"error": "No action points left. End your turn."}
            if not self.player.spend_fury(skill.fury_cost):
                return {"error": f"not enough fury (need {skill.fury_cost})"}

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
                        self.player.souls += 20

            skill.current_cooldown = skill.cooldown
            return {
                "skill_id": skill_id,
                "affected_mobs": affected_mobs,
                "fury_spent": skill.fury_cost,
                "message": f"Used {skill.name} on {len(affected_mobs)} enemies in line"
            }

        if skill.id == 104:
            if not self.player.spend_ap(1):
                return {"error": "No action points left. End your turn."}
            if not self.player.spend_fury(skill.fury_cost):
                return {"error": f"not enough fury (need {skill.fury_cost})"}

            heal = min(12, self.player.max_hp - self.player.hp)
            self.player.hp += heal
            self.player.reduce_sin(3)
            skill.current_cooldown = skill.cooldown
            return {
                "skill_id": skill_id,
                "heal": heal,
                "sin_reduced": 3,
                "new_hp": self.player.hp,
                "new_sin": self.player.sin,
                "message": f"Used {skill.name}. Restored {heal} HP, Sin reduced by 3."
            }

        if skill.id == 106:
            mob = self.get_mob_at(target_x, target_y)
            if not mob:
                return {"error": "No mob at target"}

            distance = abs(px - target_x) + abs(py - target_y)
            if distance > skill.range:
                return {"error": f"Target too far! Distance: {distance}, max range: {skill.range}"}

            if not self.has_line_of_sight(px, py, target_x, target_y):
                return {"error": "No line of sight to target!"}

            if target_x < 0 or target_x >= self.width or target_y < 0 or target_y >= self.height:
                return {"error": "target coordinates out of bounds"}

            if not self.player.spend_ap(1):
                return {"error": "No action points left. End your turn."}
            if not self.player.spend_fury(skill.fury_cost):
                return {"error": f"not enough fury (need {skill.fury_cost})"}

            final_damage = CombatSystem.apply_damage_with_sin(skill.damage, self.player.sin, is_dealing=True)
            actual = mob.take_damage(final_damage)
            mob.confused = True

            skill.current_cooldown = skill.cooldown
            return {
                "skill_id": skill_id,
                "damage": actual,
                "mob_hp": mob.hp,
                "confused": True,
                "message": f"Used {skill.name}. Dealt {actual} damage to {mob.type}. It will attack its ally next turn."
            }

        if skill.id == 105:
            if target_x != px and target_y != py:
                return {
                    "error": "Dash can only be horizontal or vertical. Click on a cell in the same row or same column."}

            if target_y == py:
                if target_x > px:
                    dx = 1
                else:
                    dx = -1
                dy = 0
            else:
                if target_y > py:
                    dy = 1
                else:
                    dy = -1
                dx = 0

            if not self.player.spend_ap(1):
                return {"error": "No action points left. End your turn."}
            if not self.player.spend_fury(skill.fury_cost):
                return {"error": f"not enough fury (need {skill.fury_cost})"}

            affected_mobs = []
            last_empty_cell = (px, py)
            max_dash = 4

            for i in range(1, max_dash + 1):
                nx = px + dx * i
                ny = py + dy * i

                if nx < 0 or nx >= self.width or ny < 0 or ny >= self.height:
                    break

                if not self.map.is_walkable(nx, ny):
                    break

                mob = self.get_mob_at(nx, ny)
                if mob:
                    final_damage = CombatSystem.apply_damage_with_sin(skill.damage, self.player.sin, is_dealing=True)
                    actual = mob.take_damage(final_damage)
                    affected_mobs.append({"mob_id": mob.id, "damage": actual, "mob_hp": mob.hp})
                    if mob.hp <= 0:
                        self.remove_mob(mob.id)
                        self.player.add_sin(1)
                        self.player.add_fury(1)
                        self.player.souls += 20
                else:
                    last_empty_cell = (nx, ny)

            if last_empty_cell != (px, py):
                self.player.position = last_empty_cell

            self.player.armor += 1

            skill.current_cooldown = skill.cooldown
            return {
                "skill_id": skill_id,
                "affected_mobs": affected_mobs,
                "new_position": {"x": self.player.position[0], "y": self.player.position[1]},
                "armor_gained": 1,
                "fury_spent": skill.fury_cost,
                "message": f"Used {skill.name}. Dealt damage to {len(affected_mobs)} enemies, moved to ({self.player.position[0]}, {self.player.position[1]}), +1 armor."
            }

        if skill.id == 108:
            directions = [(0, 1), (0, -1), (1, 0), (-1, 0)]
            summon_pos = None

            for dx, dy in directions:
                nx = px + dx
                ny = py + dy
                if 0 <= nx < self.width and 0 <= ny < self.height:
                    if self.map.is_walkable(nx, ny) and not self.get_mob_at(nx, ny):
                        summon_pos = (nx, ny)
                        break

            if not summon_pos:
                return {"error": "No free adjacent cell to summon"}

            if not self.player.spend_ap(1):
                return {"error": "No action points left. End your turn."}
            if not self.player.spend_fury(skill.fury_cost):
                return {"error": f"not enough fury (need {skill.fury_cost})"}

            new_id = max(self.mobs.keys(), default=0) + 1
            minion = Mob(
                id=new_id,
                type="chain_spirit_minion",
                hp=3,
                max_hp=3,
                position=summon_pos,
                attack_damage=4,
                armor=0,
                ap=3,
                max_ap=3,
                lifetime=3
            )
            self.mobs[new_id] = minion

            skill.current_cooldown = skill.cooldown
            return {
                "skill_id": skill_id,
                "summoned": True,
                "minion_id": new_id,
                "position": {"x": summon_pos[0], "y": summon_pos[1]},
                "message": f"Used {skill.name}. Summoned Chain Spirit at ({summon_pos[0]}, {summon_pos[1]})."
            }

        distance = abs(px - target_x) + abs(py - target_y)
        if distance > skill.range:
            return {"error": f"Target too far! Distance: {distance}, max range: {skill.range}"}

        if not self.has_line_of_sight(px, py, target_x, target_y):
            return {"error": "No line of sight to target! Something is blocking the skill."}

        if target_x < 0 or target_x >= self.width or target_y < 0 or target_y >= self.height:
            return {"error": "target coordinates out of bounds"}

        positions = CombatSystem.get_affected_positions((target_x, target_y), skill.aoe_pattern, self.width,
                                                        self.height)
        has_target = any(self.get_mob_at(x, y) for x, y in positions)
        if not has_target:
            return {"error": "No enemies in area of effect"}

        if not self.player.spend_ap(1):
            return {"error": "No action points left. End your turn."}

        if not self.player.spend_fury(skill.fury_cost):
            return {"error": f"not enough fury (need {skill.fury_cost})"}

        positions = CombatSystem.get_affected_positions((target_x, target_y), skill.aoe_pattern, self.width,
                                                        self.height)
        affected_mobs = []
        killed_count = 0

        for x, y in positions:
            mob = self.get_mob_at(x, y)
            if mob:
                if skill.aoe_pattern == "3x3":
                    if x == target_x and y == target_y:
                        damage = skill.damage
                    else:
                        damage = skill.damage // 2
                else:
                    damage = skill.damage

                final_damage = CombatSystem.apply_damage_with_sin(damage, self.player.sin, is_dealing=True)
                actual = mob.take_damage(final_damage)
                affected_mobs.append({"mob_id": mob.id, "damage": actual, "mob_hp": mob.hp})
                if mob.hp <= 0:
                    self.remove_mob(mob.id)
                    self.player.add_sin(1)
                    self.player.add_fury(1)
                    self.player.souls += 20
                    killed_count += 1

        skill.current_cooldown = skill.cooldown
        result = {
            "skill_id": skill_id,
            "affected_mobs": affected_mobs,
            "fury_spent": skill.fury_cost,
            "message": f"Used {skill.name} on {len(affected_mobs)} enemies"
        }

        if skill.id == 103 and killed_count > 0:
            heal = killed_count * 3
            self.player.hp = min(self.player.max_hp, self.player.hp + heal)
            result["heal_from_kills"] = heal
            result["message"] += f" Blood Harvest restores {heal} HP!"

        return result

    def reset_armor(self):
        if self.player:
            self.player.armor = 0

    def process_mob_turns(self) -> Dict[str, Any]:
        from enemy_logic import basic_mob_action, find_path_to_player, distance
        from llm_mob import llm_mob_action

        self.reset_armor()
        for mob in self.mobs.values():
            mob.ap = mob.max_ap

        actions = []
        any_ap_left = True
        while any_ap_left:
            any_ap_left = False
            for mob in list(self.mobs.values()):
                if mob.ap <= 0:
                    continue
                any_ap_left = True

                old_pos = mob.position

                if mob.confused:
                    closest_ally = None
                    min_dist = 999
                    for other in self.mobs.values():
                        if other.id != mob.id:
                            dist_to_other = abs(mob.position[0] - other.position[0]) + abs(
                                mob.position[1] - other.position[1])
                            if dist_to_other < min_dist:
                                min_dist = dist_to_other
                                closest_ally = other

                    if closest_ally:
                        damage = CombatSystem.apply_damage_with_sin(mob.attack_damage, self.player.sin,
                                                                    is_dealing=False)
                        closest_ally.take_damage(damage)
                        actions.append({
                            "mob_id": mob.id,
                            "action": "attack_ally",
                            "target_id": closest_ally.id,
                            "damage": damage,
                            "target_hp": closest_ally.hp
                        })
                        mob.confused = False
                        mob.ap -= 1
                        continue

                if mob.ai_type == "basic":
                    action = basic_mob_action(mob, self.player, self)
                else:
                    action = llm_mob_action(mob, self.player, self)

                action_type = action.get("action") if "action" in action else action.get("type")

                if action_type == "attack":
                    if mob.type == "bone_archer":
                        damage = CombatSystem.apply_damage_with_sin(mob.attack_damage, self.player.sin,
                                                                    is_dealing=False)
                        self.player.take_damage(damage)
                        actions.append({
                            "mob_id": mob.id,
                            "action": "attack",
                            "damage": damage,
                            "player_hp": self.player.hp
                        })
                        mob.ap -= 1
                        continue

                    if mob.type == "chain_spirit_minion":
                        neighbors = [
                            (mob.position[0], mob.position[1] - 1),
                            (mob.position[0], mob.position[1] + 1),
                            (mob.position[0] - 1, mob.position[1]),
                            (mob.position[0] + 1, mob.position[1]),
                        ]

                        attacked = False
                        for nx, ny in neighbors:
                            for other in self.mobs.values():
                                if other.type != "chain_spirit_minion" and other.id != mob.id:
                                    if other.position == (nx, ny):
                                        damage = CombatSystem.apply_damage_with_sin(mob.attack_damage, self.player.sin,
                                                                                    is_dealing=False)
                                        other.take_damage(damage)
                                        actions.append({
                                            "mob_id": mob.id,
                                            "action": "attack_enemy",
                                            "target_id": other.id,
                                            "damage": damage,
                                            "target_hp": other.hp
                                        })
                                        if other.hp <= 0:
                                            self.remove_mob(other.id)
                                        attacked = True
                                        break
                            if attacked:
                                break

                        if not attacked:
                            closest_enemy = None
                            min_dist = 999
                            for other in self.mobs.values():
                                if other.type != "chain_spirit_minion" and other.id != mob.id:
                                    dist = abs(mob.position[0] - other.position[0]) + abs(
                                        mob.position[1] - other.position[1])
                                    if dist < min_dist:
                                        min_dist = dist
                                        closest_enemy = other

                            if closest_enemy:
                                step = self.find_path_avoiding_player(mob.position, closest_enemy.position)
                                if step:
                                    dx, dy = step
                                    new_pos = (mob.position[0] + dx, mob.position[1] + dy)
                                    if self.map.is_walkable(new_pos[0], new_pos[1]) and not self.get_mob_at(new_pos[0],
                                                                                                            new_pos[1]):
                                        actions.append({
                                            "mob_id": mob.id,
                                            "action": "move",
                                            "from": {"x": mob.position[0], "y": mob.position[1]},
                                            "to": {"x": new_pos[0], "y": new_pos[1]}
                                        })
                                        self.mobs[mob.id].position = new_pos

                        mob.ap -= 1
                        continue

                    if distance(mob.position, self.player.position) == 1:
                        damage = CombatSystem.apply_damage_with_sin(mob.attack_damage, self.player.sin,
                                                                    is_dealing=False)
                        self.player.take_damage(damage)
                        actions.append({
                            "mob_id": mob.id,
                            "action": "attack",
                            "damage": damage,
                            "player_hp": self.player.hp
                        })
                        mob.ap -= 1
                    else:
                        step = find_path_to_player(mob.position, self.player.position, self)
                        if step:
                            dx, dy = step
                            new_pos = (mob.position[0] + dx, mob.position[1] + dy)
                            if self.map.is_walkable(new_pos[0], new_pos[1]) and not self.get_mob_at(new_pos[0],
                                                                                                    new_pos[1]):
                                actions.append({
                                    "mob_id": mob.id,
                                    "action": "move",
                                    "from": {"x": mob.position[0], "y": mob.position[1]},
                                    "to": {"x": new_pos[0], "y": new_pos[1]}
                                })
                                self.mobs[mob.id].position = new_pos
                                mob.ap -= 1
                            else:
                                continue
                        else:
                            continue

                elif action_type == "move":
                    direction = action.get("direction")
                    if direction:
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
                            damage = CombatSystem.apply_damage_with_sin(
                                mob.attack_damage, self.player.sin, is_dealing=False
                            )
                            self.player.take_damage(damage)
                            actions.append({
                                "mob_id": mob.id,
                                "action": "attack",
                                "damage": damage,
                                "player_hp": self.player.hp
                            })
                            mob.ap -= 1
                            continue

                        new_x = old_pos[0] + dx
                        new_y = old_pos[1] + dy
                        new_pos = (new_x, new_y)

                        if self.map.is_walkable(new_x, new_y) and new_pos != old_pos and not self.get_mob_at(new_x,
                                                                                                             new_y):
                            actions.append({
                                "mob_id": mob.id,
                                "action": "move",
                                "from": {"x": old_pos[0], "y": old_pos[1]},
                                "to": {"x": new_x, "y": new_y}
                            })
                            self.mobs[mob.id].position = new_pos
                            mob.ap -= 1
                        else:
                            damage = CombatSystem.apply_damage_with_sin(
                                mob.attack_damage, self.player.sin, is_dealing=False
                            )
                            self.player.take_damage(damage)
                            actions.append({
                                "mob_id": mob.id,
                                "action": "attack",
                                "damage": damage,
                                "player_hp": self.player.hp
                            })
                            mob.ap -= 1
                    else:
                        new_pos = action.get("new_position")
                        if new_pos and self.map.is_walkable(new_pos[0], new_pos[1]) and tuple(new_pos) != mob.position:
                            actions.append({
                                "mob_id": mob.id,
                                "action": "move",
                                "from": {"x": old_pos[0], "y": old_pos[1]},
                                "to": {"x": new_pos[0], "y": new_pos[1]}
                            })
                            self.mobs[mob.id].position = tuple(new_pos)
                            mob.ap -= 1
                        else:
                            damage = CombatSystem.apply_damage_with_sin(
                                mob.attack_damage, self.player.sin, is_dealing=False
                            )
                            self.player.take_damage(damage)
                            actions.append({
                                "mob_id": mob.id,
                                "action": "attack",
                                "damage": damage,
                                "player_hp": self.player.hp
                            })
                            mob.ap -= 1

                elif action_type == "heal":
                    target_id = action.get("target_mob_id")
                    if target_id and target_id in self.mobs and target_id != mob.id:
                        target = self.mobs[target_id]
                        heal_amount = min(8, target.max_hp - target.hp)
                        target.hp += heal_amount
                        actions.append({
                            "mob_id": mob.id,
                            "action": "heal",
                            "target_id": target_id,
                            "heal": heal_amount
                        })
                        mob.ap -= 1
                    else:
                        damage = CombatSystem.apply_damage_with_sin(
                            mob.attack_damage, self.player.sin, is_dealing=False
                        )
                        self.player.take_damage(damage)
                        actions.append({
                            "mob_id": mob.id,
                            "action": "attack",
                            "damage": damage,
                            "player_hp": self.player.hp
                        })
                        mob.ap -= 1

                elif action_type == "empower":
                    target_id = action.get("target_mob_id")
                    if target_id and target_id in self.mobs and target_id != mob.id:
                        target_mob = self.mobs[target_id]
                        damage = CombatSystem.apply_damage_with_sin(target_mob.attack_damage, self.player.sin,
                                                                    is_dealing=False)
                        self.player.take_damage(damage)
                        actions.append({
                            "mob_id": mob.id,
                            "action": "empower",
                            "target_mob_id": target_id,
                            "bonus_damage": damage,
                            "player_hp": self.player.hp
                        })
                        mob.ap -= 1
                    else:
                        damage = CombatSystem.apply_damage_with_sin(
                            mob.attack_damage, self.player.sin, is_dealing=False
                        )
                        self.player.take_damage(damage)
                        actions.append({
                            "mob_id": mob.id,
                            "action": "attack",
                            "damage": damage,
                            "player_hp": self.player.hp
                        })
                        mob.ap -= 1

                else:
                    damage = CombatSystem.apply_damage_with_sin(
                        mob.attack_damage, self.player.sin, is_dealing=False
                    )
                    self.player.take_damage(damage)
                    actions.append({
                        "mob_id": mob.id,
                        "action": "attack",
                        "damage": damage,
                        "player_hp": self.player.hp
                    })
                    mob.ap -= 1

        return {"actions": actions}

    def check_door_transition(self, new_x: int, new_y: int) -> bool:
        door = next((d for d in self.map.doors if d.position == (new_x, new_y)), None)
        if door:
            if door.name == "left_door":
                return False                
            if len(self.mobs) > 0:
                return False
            for d in self.map.doors:
                if d.name == "right_door":
                    d.is_open = True
                    
            self.next_room()
            return True
            
        return False

    def next_room(self):
        from map_generator import generate_room
       
        is_new_level = False
        if self.current_room < 3:
            self.current_room += 1
        else:
            self.current_room = 1
            self.current_level += 1
            is_new_level = True

        new_item_id = len(self.player.inventory) + 1
        if is_new_level:
            self.player.max_hp += 20
            self.player.hp = self.player.max_hp
            
            self.player.inventory.append(
                Item(id=new_item_id, name="holy_grail", type="health_potion", value=50, position=(0,0))
            )
            print(f"[ПЕРЕХОД] Новый Уровень {self.current_level}! Здоровье ПОЛНОСТЬЮ восстановлено.")
        else:
            self.player.inventory.append(
                Item(id=new_item_id, name="health_potion", type="health_potion", value=20, position=(0,0))
            )
            print(f"[НАГРАДА] Комната зачищена. Зелье добавлено в инвентарь.")

        next_seed = 42 + self.current_level * 10 + self.current_room
        
        game_map, new_mobs, new_items = generate_room(
            seed=next_seed, 
            difficulty=self.current_level, 
            room_id=self.current_room
        )
        
        self.map = game_map
        self.mobs = {mob.id: mob for mob in new_mobs}
        self.items = {item.id: item for item in new_items}
        
        if is_new_level:
            self.player.position = (self.width // 2, self.height // 2)
        else:
            self.player.position = (1, self.height // 2)
            
        self.player.reset_ap()
        self.turn_count = 0