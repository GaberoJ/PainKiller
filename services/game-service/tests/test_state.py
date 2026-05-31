import sys
from pathlib import Path
from map_generator import reset_game_state


def test_move_player():
    state = reset_game_state(seed=42)
    initial_pos = state.player.position
    result = state.move_player("right")
    assert result["position"]["x"] == initial_pos[0] + 1
    assert "error" not in result


def test_attack_and_kill():
    state = reset_game_state(seed=42)
    mob_id = list(state.mobs.keys())[0]
    mob = state.mobs[mob_id]
    mob.hp = 5
    state.player.position = (mob.position[0] - 1, mob.position[1])
    result = state.attack_mob(mob_id)
    assert result["damage"] >= 1
    if mob.hp <= 0:
        assert mob_id not in state.mobs


def test_pick_item():
    state = reset_game_state(seed=42)
    item_id = list(state.items.keys())[0]
    item = state.items[item_id]
    state.player.position = (item.position[0] - 1, item.position[1])
    state.move_player("right")
    assert len(state.player.inventory) >= 1
    assert item_id not in state.items