import sys
from pathlib import Path
import pytest
from state import GameState
from map_generator import reset_game_state


class TestCombatSystem:
    def test_player_initial_hp(self):
        state = reset_game_state(seed=42)
        assert state.player.hp == 100

    def test_player_takes_damage(self):
        state = reset_game_state(seed=42)
        initial_hp = state.player.hp
        damage_taken = state.player.take_damage(15)
        assert damage_taken == 15
        assert state.player.hp == initial_hp - 15

    def test_armor_reduces_damage(self):
        state = reset_game_state(seed=42)
        state.player.armor = 5
        damage_taken = state.player.take_damage(10)
        assert damage_taken == 5
        assert state.player.hp == 95

    def test_armor_minimum_one_damage(self):
        state = reset_game_state(seed=42)
        state.player.armor = 100
        damage_taken = state.player.take_damage(10)
        assert damage_taken == 1
        assert state.player.hp == 99

    def test_defend_increases_armor(self):
        state = reset_game_state(seed=42)
        initial_armor = state.player.armor
        result = state.defend()
        assert state.player.armor == initial_armor + 2
        assert result["armor_gained"] == 2

    def test_skip_turn_recovers_hp(self):
        state = reset_game_state(seed=42)
        state.player.hp = 50
        result = state.skip_turn()
        assert state.player.hp == 52
        assert result["hp_recovered"] == 2

    def test_skip_turn_cannot_exceed_max_hp(self):
        state = reset_game_state(seed=42)
        state.player.hp = 99
        result = state.skip_turn()
        assert state.player.hp == 100
        assert result["hp_recovered"] == 1

    def test_attack_reduces_mob_hp(self):
        state = reset_game_state(seed=42)
        mob_id = list(state.mobs.keys())[0]
        mob = state.mobs[mob_id]
        initial_hp = mob.hp
        state.player.position = (mob.position[0] - 1, mob.position[1])
        state.attack_mob(mob_id)
        assert state.mobs[mob_id].hp < initial_hp

    def test_mob_dies_when_hp_zero(self):
        state = reset_game_state(seed=42)
        mob_id = list(state.mobs.keys())[0]
        mob = state.mobs[mob_id]
        mob.hp = 5
        state.player.position = (mob.position[0] - 1, mob.position[1])
        state.attack_mob(mob_id)
        assert mob.hp <= 0 or mob_id not in state.mobs

    def test_killing_mob_increases_sin_and_fury(self):
        state = reset_game_state(seed=42)
        initial_sin = state.player.sin
        initial_fury = state.player.fury

        mob_id = list(state.mobs.keys())[0]
        mob = state.mobs[mob_id]
        mob.hp = 5
        state.player.position = (mob.position[0] - 1, mob.position[1])
        state.attack_mob(mob_id)

        if mob_id not in state.mobs:
            assert state.player.sin == initial_sin + 1
            assert state.player.fury == initial_fury + 1

    def test_attack_requires_adjacent(self):
        state = reset_game_state(seed=42)
        state.player.position = (10, 10)
        far_mob = list(state.mobs.values())[0]
        far_mob.position = (15, 15)
        result = state.attack_mob(far_mob.id)
        assert "error" in result
        assert "not adjacent" in result["error"]

    def test_move_player_changes_position(self):
        state = reset_game_state(seed=42)
        initial_pos = state.player.position
        result = state.move_player("right")
        assert state.player.position != initial_pos
        assert result["position"]["x"] == initial_pos[0] + 1

    def test_move_player_blocked_by_wall(self):
        state = reset_game_state(seed=42)
        state.player.position = (0, 10)
        result = state.move_player("left")
        assert "error" in result
        assert "blocked" in result["error"]

    def test_victory_when_no_mobs(self):
        state = reset_game_state(seed=42)
        for mob_id in list(state.mobs.keys()):
            state.mobs[mob_id].hp = 0
            state.remove_mob(mob_id)
        state.check_game_end()
        assert state.game_over is True
        assert state.victory is True

    def test_defeat_when_player_hp_zero(self):
        state = reset_game_state(seed=42)
        state.player.hp = 0
        state.check_game_end()
        assert state.game_over is True
        assert state.victory is False