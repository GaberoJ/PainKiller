import random
from typing import List, Tuple, Dict, Any
from state import Map, Door, Mob, Item, Player, Skill, GameState
import os


def generate_room(seed: int = None, difficulty: int = 1, room_id: int = 1) -> Tuple[Map, List[Mob], List[Item]]:
    if seed is None:
        seed = int(os.getenv("SEED", 42))
    random.seed(seed)

    width = 13
    height = 13
    middle = height // 2

    walls = [[False for _ in range(width)] for _ in range(height)]

    for x in range(width):
        walls[0][x] = True
        walls[height - 1][x] = True
    for y in range(height):
        walls[y][0] = True
        walls[y][width - 1] = True

    if room_id != 3:
        num_internal_walls = random.randint(2, 4)
        for _ in range(num_internal_walls):
            wx = random.randint(2, width - 3)
            wy = random.randint(2, height - 3)
            walls[wy][wx] = True

    doors = []
    if room_id == 1:
        #walls[5][width - 1] = False
        walls[middle][width - 1] = False
        # doors.append(Door(id=1, name="right_door", position=(width - 1, 5), is_open=False))
        doors.append(Door(id=2, name="right_door", position=(width - 1, middle), is_open=False))

    elif room_id == 2:
        # walls[5][0] = False
        walls[middle][0] = False
        # doors.append(Door(id=3, name="left_door", position=(0, 5), is_open=False))
        doors.append(Door(id=4, name="left_door", position=(0, middle), is_open=False))

        # walls[5][width - 1] = False
        walls[middle][width - 1] = False
        # doors.append(Door(id=1, name="right_door", position=(width - 1, 5), is_open=False))
        doors.append(Door(id=2, name="right_door", position=(width - 1, middle), is_open=False))

    elif room_id == 3:
        # walls[5][0] = False
        walls[middle][0] = False
        # doors.append(Door(id=3, name="left_door", position=(0, 5), is_open=False))
        doors.append(Door(id=4, name="left_door", position=(0, middle), is_open=False))

    game_map = Map(width=width, height=height, walls=walls, doors=doors)

    mobs = []
    occupied_positions = set()
    occupied_positions.add((middle, middle))

    if room_id == 3:
        if difficulty == 3:
            boss = Mob(
                id=1,
                type="architect",
                hp=150,
                max_hp=150,
                position=(width - 3, middle),
                attack_damage=20,
                ap=3,
                max_ap=3
            )
        else:
            boss = Mob(
                id=1,
                type="harvester",
                hp=60 + difficulty * 20,
                max_hp=60 + difficulty * 20,
                position=(width - 3, middle),
                attack_damage=12 + difficulty * 2,
                ap=2,
                max_ap=2
            )
        mobs.append(boss)

        statue = Mob(
            id=99,
            type="statue",
            hp=50,
            max_hp=50,
            position=(middle, middle),
            attack_damage=0,
            ap=0,
            max_ap=0
        )
        mobs.append(statue)

    else:
        mob_types = ["gnarl_hound", "chain_spirit", "bone_archer", "doubter"]
        num_mobs = 2 + difficulty

        for i in range(num_mobs):
            while True:
                x = random.randint(1, width - 2)
                y = random.randint(1, height - 2)
                if not walls[y][x] and (x, y) not in occupied_positions:
                    if x == 11 and (y == 5 or y == 6):
                        continue
                    occupied_positions.add((x, y))
                    m_type = random.choice(mob_types)
                    ai_type = "llm" if m_type == "doubter" else "basic"
                    test_hp = (25 + difficulty * 5) - 10
                    test_hp = max(5, test_hp)

                    mobs.append(Mob(
                        id=i + 1,
                        type=m_type,
                        hp=test_hp,
                        max_hp=test_hp,
                        position=(x, y),
                        attack_damage=4 + difficulty,
                        ai_type = ai_type
                    ))
                    break

    items = []
    if room_id != 3:
        for _ in range(100):
            x = random.randint(1, width - 2)
            y = random.randint(1, height - 2)
            if not walls[y][x] and (x, y) not in occupied_positions:
                item_type = random.choice(["health_potion", "sin_potion"])
                if item_type == "health_potion":
                    value = 15 + difficulty * 5
                    name = "health_potion"
                else:
                    value = 2 + difficulty
                    name = "sin_potion"
                item_id = 1000 + room_id * 10 + random.randint(1, 1000)
                item = Item(id=item_id, name=name, type=item_type, value=value, position=(x, y))
                items.append(item)
                break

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
            description="Attack all enemies in a cross shape (up, down, left, right) up to 3 cells away",
            fury_cost=2,
            cooldown=1,
            damage=6,
            aoe_pattern="cross_3",
            range=0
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
    center_x = map_width // 2 + 1
    center_y = map_height // 2 + 1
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
        max_ap=5,
        souls = 100
    )


def reset_game_state(seed: int = None, difficulty: int = 1) -> GameState:
    """Создаёт полностью новый GameState с заданным сидом."""
    if seed is None:
        seed = int(os.getenv("SEED", 42))
    game_map, mobs, items = generate_room(seed, difficulty, room_id=1)

    state = GameState(width=game_map.width, height=game_map.height)
    state.map = game_map
    state.current_level = difficulty
    state.current_room = 1
    state.player = create_starting_player(game_map.width, game_map.height)
    state.mobs = {mob.id: mob for mob in mobs}
    state.items = {item.id: item for item in items}
    return state


def get_skill_by_id(skill_id: int) -> Skill:
    """Возвращает скилл по ID для добавления игроку"""
    skills = {
        1: Skill(
            id=1,
            name="Righteous Blade",
            description="Single target attack dealing 10 damage",
            fury_cost=1,
            cooldown=0,
            damage=10,
            aoe_pattern="single",
            range=1
        ),
        2: Skill(
            id=2,
            name="Chain of Pain",
            description="Attack all enemies in a cross shape (up, down, left, right) up to 3 cells away",
            fury_cost=2,
            cooldown=1,
            damage=6,
            aoe_pattern="cross_3",
            range=0
        ),
        101: Skill(
            id=101,
            name="Circle of Penance",
            description="Deals 3 damage to all enemies within 2 cells radius",
            fury_cost=3,
            cooldown=2,
            damage=3,
            aoe_pattern="circle_2",
            range=0
        ),
        102: Skill(
            id=102,
            name="Corruption Explosion",
            description="8 damage in center, 4 on edges of 3x3 square",
            fury_cost=3,
            cooldown=2,
            damage=8,
            aoe_pattern="3x3",
            range=4
        ),
        103: Skill(
            id=103,
            name="Blood Harvest",
            description="Deals 6 damage to all enemies in a cross shape (up, down, left, right) up to 3 cells away. Restores 3 HP for each enemy killed.",
            fury_cost=4,
            cooldown=3,
            damage=6,
            aoe_pattern="cross_3",
            range=0
        ),
        104: Skill(
            id=104,
            name="Atonement",
            description="Restores 12 HP and reduces Sin by 3. No target needed. Use when low on health or high on Sin.",
            fury_cost=3,
            cooldown=2,
            damage=0,
            aoe_pattern="self",
            range=0
        ),
        105: Skill(
            id=105,
            name="Divine Dash",
            description="Dash 4 cells horizontally or vertically, dealing 6 damage to all enemies in the path. Cannot pass through walls or stop on enemy cells. Gain +1 armor.",
            fury_cost=2,
            cooldown=1,
            damage=6,
            aoe_pattern="line_4",
            range=4
        ),
        106: Skill(
            id=106,
            name="Whisper of Sin",
            description="Deals 2 damage to a visible enemy and forces it to attack its nearest ally on its next turn.",
            fury_cost=2,
            cooldown=2,
            damage=2,
            aoe_pattern="single",
            range=999
        ),
        108: Skill(
            id=108,
            name="Summon Chain Spirit",
            description="Summons a Chain Spirit minion (3 HP, 4 attack) on an adjacent empty cell. The minion fights for you for 3 turns.",
            fury_cost=3,
            cooldown=4,
            damage=0,
            aoe_pattern="single",
            range=1
        ),
    }
    return skills.get(skill_id)


def get_random_boss_skills(count: int = 2, exclude_ids: list = None, exclude_shop_ids: list = None) -> List[Skill]:
    if exclude_ids is None:
        exclude_ids = []
    if exclude_shop_ids is None:
        exclude_shop_ids = []

    boss_skill_ids = [101, 102, 103, 104, 105, 106, 108]
    available_ids = [sid for sid in boss_skill_ids if sid not in exclude_ids and sid not in exclude_shop_ids]
    random.shuffle(available_ids)
    selected_ids = available_ids[:count]
    skills = []
    for sid in selected_ids:
        skill = get_skill_by_id(sid)
        if skill:
            skills.append(skill)
    return skills