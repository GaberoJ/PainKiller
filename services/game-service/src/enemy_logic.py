import random
from typing import Dict, Any, List, Tuple, Optional
from state import Mob, Player, GameState


def find_path_to_player(start: Tuple[int, int], target: Tuple[int, int], game_state: GameState) -> Optional[
    Tuple[int, int]]:
    """BFS поиск следующего шага к игроку, игнорируя других мобов."""
    from collections import deque

    if start == target:
        return None

    sx, sy = start
    tx, ty = target

    directions = [("up", 0, -1), ("down", 0, 1), ("left", -1, 0), ("right", 1, 0)]

    queue = deque([(sx, sy, [])])
    visited = {(sx, sy)}

    while queue:
        x, y, path = queue.popleft()

        for dir_name, dx, dy in directions:
            nx, ny = x + dx, y + dy

            if (nx, ny) == (tx, ty):
                if path:
                    first_step = path[0]
                else:
                    first_step = (dx, dy)
                for dir_name2, dx2, dy2 in directions:
                    if (dx2, dy2) == first_step:
                        return (dx2, dy2)
                return (dx, dy)

            if not game_state.map.is_walkable(nx, ny):
                continue

            if game_state.get_mob_at(nx, ny) is not None:
                continue

            if (nx, ny) not in visited:
                visited.add((nx, ny))
                new_path = path + [(dx, dy)]
                queue.append((nx, ny, new_path))

    return None


def distance(p1: Tuple[int, int], p2: Tuple[int, int]) -> int:
    """Манхэттенское расстояние."""
    return abs(p1[0] - p2[0]) + abs(p1[1] - p2[1])


def line_of_sight(ax: int, ay: int, bx: int, by: int, game_state: GameState) -> bool:
    """Проверяет, есть ли прямая видимость по прямой линии (без стен)."""
    if ax == bx:
        step = 1 if by > ay else -1
        for y in range(ay + step, by, step):
            if not game_state.map.is_walkable(ax, y):
                return False
        return True
    elif ay == by:
        step = 1 if bx > ax else -1
        for x in range(ax + step, bx, step):
            if not game_state.map.is_walkable(x, ay):
                return False
        return True
    return False


def basic_mob_action(mob: Mob, player: Player, game_state: GameState) -> Dict[str, Any]:
    """
    AI для обычных мобов в зависимости от типа.
    """
    mob_pos = mob.position
    player_pos = player.position
    dist = distance(mob_pos, player_pos)

    # Гниль-пёс: двигается к игроку, атакует если рядом
    if mob.type == "gnarl_hound":
        if dist == 1:
            return {"type": "attack"}
        else:
            step = find_path_to_player(mob_pos, player_pos, game_state)
            if step:
                dx, dy = step
                new_pos = (mob_pos[0] + dx, mob_pos[1] + dy)
                if new_pos != mob_pos:
                    return {"type": "move", "new_position": new_pos}
            return {"type": "attack"}

    # Цепной дух: может телепортироваться на 2 клетки
    elif mob.type == "chain_spirit":
        if dist <= 1:
            return {"type": "attack"}

        if random.random() < 0.3 and not hasattr(mob, "teleport_cooldown"):
            teleport_positions = []
            for dx in range(-2, 3):
                for dy in range(-2, 3):
                    if abs(dx) + abs(dy) <= 2:
                        nx, ny = mob_pos[0] + dx, mob_pos[1] + dy
                        if game_state.map.is_walkable(nx, ny) and (nx, ny) != player_pos:
                            if not game_state.get_mob_at(nx, ny):
                                teleport_positions.append((nx, ny))
            if teleport_positions:
                new_pos = random.choice(teleport_positions)
                if new_pos != mob_pos:
                    mob.teleport_cooldown = 2
                    return {"type": "move", "new_position": new_pos}
                else:
                    return {"type": "attack"}

        step = find_path_to_player(mob_pos, player_pos, game_state)
        if step:
            dx, dy = step
            new_pos = (mob_pos[0] + dx, mob_pos[1] + dy)
            if new_pos != mob_pos:
                return {"type": "move", "new_position": new_pos}
        return {"type": "attack"}

    # Костяной стрелок: стреляет с расстояния
    elif mob.type == "bone_archer":
        has_los = game_state.has_line_of_sight(mob_pos[0], mob_pos[1], player_pos[0], player_pos[1])
        if has_los and dist <= 4:
            return {"type": "attack"}
        else:
            print("BONE_ARCHER: MOVING to player")
            step = find_path_to_player(mob_pos, player_pos, game_state)
            if step:
                dx, dy = step
                new_pos = (mob_pos[0] + dx, mob_pos[1] + dy)
                if new_pos != mob_pos:
                    return {"type": "move", "new_position": new_pos}
            return {"type": "attack"}

    return {"type": "attack"}