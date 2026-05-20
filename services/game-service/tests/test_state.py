import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from state import GameState


def test_move_player():
    s = GameState()
    pos_before = s.player["position"].copy()
    res = s.move_player("right")
    assert res["position"]["x"] == pos_before["x"] + 1


def test_attack_and_kill():
    s = GameState()
    mob_id = 1
    res = s.attack_mob(mob_id)
    assert res["damage"] == 10
    while s.mobs[mob_id]["hp"] > 0:
        s.attack_mob(mob_id)
    assert s.mobs[mob_id]["hp"] == 0


def test_pick_item():
    s = GameState()
    assert len(s.player["inventory"]) >= 1
    res = s.pick_item(1)
    assert any(i["id"] == 1 for i in s.player["inventory"])
