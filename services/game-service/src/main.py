from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from .state import state
import uvicorn


app = FastAPI()


class Direction(BaseModel):
    direction: str


class MobId(BaseModel):
    mob_id: int


class ItemId(BaseModel):
    item_id: int


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/player")
def get_player():
    return state.get_player()


@app.post("/move")
def move(d: Direction):
    try:
        return state.move_player(d.direction)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/attack")
def attack(m: MobId):
    try:
        return state.attack_mob(m.mob_id)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))


@app.post("/pick")
def pick(i: ItemId):
    try:
        return state.pick_item(i.item_id)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))


@app.get("/map")
def get_map():
    return state.get_map()


if __name__ == "__main__":
    uvicorn.run(app, host="localhost", port=8000)