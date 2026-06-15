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
        return 0 <= x < self.width and 0 <= y < self.height and not self.walls[y][x]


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
        """Добавляет скилл игроку (если есть свободный слот и скилл ещё не изучен)"""
        for s in self.player.skills:
            if s.id == skill.id:
                return False

        if len(self.player.skills) < 4:
            self.player.skills.append(skill)
            return True
        return False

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
        if not self.player.spend_ap(1):
            return {"error": "No action points left. End your turn."}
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
            return {"message": f"Вы перешли в Комнату {self.current_room} Уровня {self.current_level}!"}
        if not self.map.is_walkable(nx, ny):
            return {"error": "blocked by wall or out of bounds"}
        if not self.player.spend_ap(1):
            return {"error": "No action points left. End your turn."}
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
        """Проверяет, есть ли прямая видимость без стен"""
        if from_x == to_x and from_y == to_y:
            return True
        dx = to_x - from_x
        dy = to_y - from_y
        step_x = 1 if dx > 0 else -1 if dx < 0 else 0
        step_y = 1 if dy > 0 else -1 if dy < 0 else 0
        steps = max(abs(dx), abs(dy))
        x = from_x
        y = from_y
        for _ in range(steps):
            x += step_x
            y += step_y
            if x == to_x and y == to_y:
                return True
            if not self.map.is_walkable(x, y):
                return False
        return True

    def use_skill(self, skill_id: int, target_x: int, target_y: int) -> Dict[str, Any]:
        skill = next((s for s in self.player.skills if s.id == skill_id), None)
        if not skill:
            return {"error": "skill not found"}
        if skill.current_cooldown > 0:
            return {"error": f"skill on cooldown ({skill.current_cooldown} turns left)"}
        px, py = self.player.position
        distance = abs(px - target_x) + abs(py - target_y)
        if distance > skill.range:
            return {"error": f"Target too far! Distance: {distance}, max range: {skill.range}"}

        if not self.has_line_of_sight(px, py, target_x, target_y):
            return {"error": "No line of sight to target! Something is blocking the skill."}

        if target_x < 0 or target_x >= self.width or target_y < 0 or target_y >= self.height:
            return {"error": "target coordinates out of bounds"}

        if not self.player.spend_ap(1):
            return {"error": "No action points left. End your turn."}

        if not self.player.spend_fury(skill.fury_cost):
            return {"error": f"not enough fury (need {skill.fury_cost})"}

        positions = CombatSystem.get_affected_positions((target_x, target_y), skill.aoe_pattern, self.width,
                                                        self.height)
        affected_mobs = []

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
        skill.current_cooldown = skill.cooldown
        return {
            "skill_id": skill_id,
            "affected_mobs": affected_mobs,
            "fury_spent": skill.fury_cost,
            "message": f"Used {skill.name} on {len(affected_mobs)} enemies"
        }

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

                if mob.ai_type == "basic":
                    action = basic_mob_action(mob, self.player, self)
                else:
                    action = llm_mob_action(mob, self.player, self)

                action_type = action.get("action") if "action" in action else action.get("type")

                if action_type == "attack":
                    if distance(mob.position, self.player.position) == 1:
                        damage = CombatSystem.apply_damage_with_sin(mob.attack_damage, self.player.sin, is_dealing=False)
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
                            if self.map.is_walkable(new_pos[0], new_pos[1]) and not self.get_mob_at(new_pos[0], new_pos[1]):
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

                        if self.map.is_walkable(new_x, new_y) and new_pos != old_pos and not self.get_mob_at(new_x, new_y):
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
                        damage = CombatSystem.apply_damage_with_sin(target_mob.attack_damage, self.player.sin, is_dealing=False)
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
            if len(self.mobs) > 0:
                return False
            for d in self.map.doors:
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

        from state import Item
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