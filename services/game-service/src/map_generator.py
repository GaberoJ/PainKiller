import random
from typing import List, Tuple, Dict, Any
from state import Map, Mob, Item, Player, Skill, GameState


def generate_room(seed: int = 42, difficulty: int = 1) -> Tuple[Map, List[Mob], List[Item]]:
    """Генерирует комнату 12x12 со стенами, мобами и предметами."""
    random.seed(seed)

    width = 12
    height = 12

    walls = [[False for _ in range(width)] for _ in range(height)]

    for x in range(width):
        walls[0][x] = True
        walls[height - 1][x] = True
    for y in range(height):
        walls[y][0] = True
        walls[y][width - 1] = True

    num_internal_walls = random.randint(2, 4)
    for _ in range(num_internal_walls):
        wx = random.randint(2, width - 3)
        wy = random.randint(2, height - 3)
        walls[wy][wx] = True

    game_map = Map(width=width, height=height, walls=walls)

    mobs = []
    occupied_positions = set()

    mob_types = ["gnarl_hound", "chain_spirit", "bone_archer", "doubter"]
    num_mobs = 3 + difficulty

    for i in range(num_mobs):
        while True:
            x = random.randint(1, width - 2)
            y = random.randint(1, height - 2)
            if not walls[y][x] and (x, y) not in occupied_positions and (x, y) != (0, 0):
                occupied_positions.add((x, y))
                break

        mob_type = random.choice(mob_types)
        if mob_type == "gnarl_hound":
            hp = 12
            attack = 4
            armor = 0
            ai_type = "basic"
            ap = 3
            max_ap = 3
        elif mob_type == "chain_spirit":
            hp = 8
            attack = 5
            armor = 0
            ai_type = "basic"
            ap = 3
            max_ap = 3
        elif mob_type == "bone_archer":
            hp = 10
            attack = 3
            armor = 0
            ai_type = "basic"
            ap = 3
            max_ap = 3
        elif mob_type == "doubter":
            hp = 20
            attack = 6
            armor = 1
            ai_type = "llm"
            ap = 3
            max_ap = 3
        else:
            hp = 10
            attack = 3
            armor = 0
            ai_type = "basic"
            ap = 3
            max_ap = 3

        mob = Mob(
            id=i + 1,
            type=mob_type,
            hp=hp,
            max_hp=hp,
            position=(x, y),
            attack_damage=attack,
            armor=armor,
            ai_type=ai_type,
            ap=ap,
            max_ap=max_ap
        )
        mobs.append(mob)

    items = []
    item_types = ["health_potion", "sin_potion", "grenade"]
    num_items = random.randint(1, 2)

    for i in range(num_items):
        while True:
            x = random.randint(1, width - 2)
            y = random.randint(1, height - 2)
            if not walls[y][x] and (x, y) not in occupied_positions:
                occupied_positions.add((x, y))
                break

        item_type = random.choice(item_types)
        if item_type == "health_potion":
            value = random.randint(10, 20)
        elif item_type == "sin_potion":
            value = 2
        else:
            value = 10

        item = Item(
            id=i + 1,
            name=item_type,
            type=item_type,
            value=value,
            position=(x, y)
        )
        items.append(item)

    return game_map, mobs, items


def create_starting_skills() -> List[Skill]:
    """Создаёт начальные скиллы для игрока."""
    return [
        Skill(
            id=1,
            name="Righteous Blade",
            description="Single target attack dealing 10 damage",
            fury_cost=1,
            cooldown=0,
            damage=10,
            aoe_pattern="single",
            range=1
        ),
        Skill(
            id=2,
            name="Chain of Pain",
            description="Attack all enemies in a horizontal line",
            fury_cost=2,
            cooldown=1,
            damage=6,
            aoe_pattern="line_3",
            range=2
        )
    ]


def create_starting_items() -> List[Item]:
    """Создаёт начальные предметы в инвентаре игрока."""
    return [
        Item(
            id=1,
            name="health_potion",
            type="health_potion",
            value=15,
            position=(0, 0)
        )
    ]


def create_starting_player(map_width: int = 12, map_height: int = 12) -> Player:
    """Создаёт начальное состояние игрока в центре карты с AP=3."""
    center_x = map_width // 2
    center_y = map_height // 2
    return Player(
        hp=100,
        max_hp=100,
        position=(center_x, center_y),
        inventory=create_starting_items(),
        skills=create_starting_skills(),
        fury=5,
        max_fury=10,
        sin=0,
        armor=0,
        ap=5,
        max_ap=5
    )


def reset_game_state(seed: int = 42, difficulty: int = 1) -> GameState:
    """Создаёт полностью новый GameState с заданным сидом."""
    game_map, mobs, items = generate_room(seed, difficulty)

    state = GameState(width=game_map.width, height=game_map.height)
    state.map = game_map
    state.player = create_starting_player(game_map.width, game_map.height)

    mob_dict = {}
    for mob in mobs:
        mob_dict[mob.id] = mob
    state.mobs = mob_dict

    item_dict = {}
    for item in items:
        item_dict[item.id] = item
    state.items = item_dict

    state.turn_count = 0
    state.game_over = False
    state.victory = False

    return state