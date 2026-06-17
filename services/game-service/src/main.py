import sys
from pathlib import Path
import os
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Optional
from contextlib import asynccontextmanager
from map_generator import reset_game_state
from state import GameState

game_state: Optional[GameState] = None


class Direction(BaseModel):
    direction: str


class MobId(BaseModel):
    mob_id: int


class ItemId(BaseModel):
    item_id: int


class SkillUse(BaseModel):
    skill_id: int
    target_x: int
    target_y: int


class ResetRequest(BaseModel):
    seed: int = 42
    difficulty: int = 1


def get_state() -> GameState:
    global game_state
    if game_state is None:
        seed = int(os.getenv("SEED", 42))
        game_state = reset_game_state(seed=seed)
    return game_state


@asynccontextmanager
async def lifespan(app: FastAPI):
    global game_state
    if game_state is None:
        seed = int(os.getenv("SEED", 42))
        game_state = reset_game_state(seed=seed)
    yield

class AddSkillRequest(BaseModel):
    skill_id: int

app = FastAPI(lifespan=lifespan)


@app.post("/add_skill")
def add_skill(req: AddSkillRequest):
    state = get_state()
    from map_generator import get_skill_by_id
    skill = get_skill_by_id(req.skill_id)
    if not skill:
        raise HTTPException(status_code=404, detail="Skill not found")
    price = 0
    if req.skill_id == 101:
        price = 50
    elif req.skill_id == 102:
        price = 70
    elif req.skill_id == 103:
        price = 80
    elif req.skill_id == 104:
        price = 60
    elif req.skill_id == 106:
        price = 60
    elif req.skill_id == 105:
        price = 70
    elif req.skill_id == 108:
        price = 100
    else:
        raise HTTPException(status_code=400, detail="Unknown skill ID")

    if state.player.souls < price:
        raise HTTPException(
            status_code=400,
            detail=f"Not enough souls. Need {price}, have {state.player.souls}"
        )

    if state.add_skill(skill):
        state.player.souls -= price
        return {"message": f"Skill {skill.name} added", "souls": state.player.souls}
    else:
        raise HTTPException(status_code=400, detail="Skill already learned")

@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/state")
def get_full_state():
    state = get_state()
    return state.to_dict()


@app.get("/player")
def get_player():
    state = get_state()
    if state.player is None:
        raise HTTPException(status_code=404, detail="Player not initialized")
    return state.player.to_dict()


@app.get("/map")
def get_map():
    state = get_state()
    if state.map is None:
        raise HTTPException(status_code=404, detail="Map not initialized")
    return {
        "width": state.map.width,
        "height": state.map.height,
        "walls": state.map.walls,
        "mobs": [mob.to_dict() for mob in state.mobs.values()],
        "items": [item.to_dict() for item in state.items.values()]
    }


@app.post("/move")
def move(d: Direction):
    state = get_state()
    if state.game_over:
        raise HTTPException(status_code=400, detail="Game already over")
    try:
        result = state.move_player(d.direction)
        if "error" in result:
            raise HTTPException(status_code=400, detail=result["error"])
        state.check_game_end()
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/attack")
def attack(m: MobId):
    state = get_state()
    if state.game_over:
        raise HTTPException(status_code=400, detail="Game already over")
    try:
        result = state.attack_mob(m.mob_id)
        if "error" in result:
            raise HTTPException(status_code=400, detail=result["error"])
        state.check_game_end()
        return result
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))


@app.post("/pick")
def pick(i: ItemId):
    state = get_state()
    if state.game_over:
        raise HTTPException(status_code=400, detail="Game already over")
    try:
        result = state.use_item(i.item_id)
        if "error" in result:
            raise HTTPException(status_code=400, detail=result["error"])
        state.check_game_end()
        return result
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))


@app.post("/action/defend")
def action_defend():
    state = get_state()
    if state.game_over:
        raise HTTPException(status_code=400, detail="Game already over")
    result = state.defend()
    state.check_game_end()
    return result


@app.post("/action/skip_turn")
def action_skip_turn():
    state = get_state()
    if state.game_over:
        raise HTTPException(status_code=400, detail="Game already over")
    result = state.skip_turn()
    state.check_game_end()
    return result


@app.post("/action/use_skill")
def action_use_skill(s: SkillUse):
    state = get_state()
    if state.game_over:
        raise HTTPException(status_code=400, detail="Game already over")
    result = state.use_skill(s.skill_id, s.target_x, s.target_y)
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
    state.check_game_end()
    return result


@app.post("/action/use_item")
def action_use_item(i: ItemId):
    state = get_state()
    if state.game_over:
        raise HTTPException(status_code=400, detail="Game already over")
    result = state.use_item(i.item_id)
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
    state.check_game_end()
    return result


@app.post("/end_turn")
def end_turn():
    state = get_state()
    if state.game_over:
        raise HTTPException(status_code=400, detail="Game already over")
    mob_result = state.process_mob_turns()
    state.advance_turn()
    state.player.reset_ap()
    state.check_game_end()
    return {
        "message": "Turn ended",
        "game_over": state.game_over,
        "victory": state.victory,
        "ap": state.player.ap,
        "max_ap": state.player.max_ap,
        "mob_actions": mob_result["actions"]
    }


@app.post("/reset")
def reset(req: ResetRequest = ResetRequest()):
    global game_state
    game_state = reset_game_state(seed=req.seed, difficulty=req.difficulty)
    return {"message": "Game reset", "seed": req.seed, "difficulty": req.difficulty}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)