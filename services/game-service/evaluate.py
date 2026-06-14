import os
import json
import requests
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

def resolve_url(env_key: str, default_local: str) -> str:
    url = os.getenv(env_key, default_local)
    if "game-service" in url and not os.path.exists("/.dockerenv"):
        url = url.replace("game-service", "127.0.0.1")
    if "mcp-server" in url and not os.path.exists("/.dockerenv"):
        url = url.replace("mcp-server", "127.0.0.1")
    return url

BASE_URL = resolve_url("GAME_SERVICE_URL", "http://127.0.0.1:8000")
AGENT_URL = resolve_url("MCP_SERVER_URL", "http://127.0.0.1:5001")
DEFAULT_SEED = int(os.getenv("SEED", 42))

class GameEvaluator:
    def __init__(self, base_url: str = BASE_URL):
        self.base_url = base_url

    def run_session(self, agent_id: str, agent_brain_callback, seed: int) -> dict:
        print(f"=== Запуск сессии оценки | Агент: {agent_id} | Сид: {seed} ===")
        
        try:
            requests.post(f"{self.base_url}/reset", json={"seed": seed, "difficulty": 1})
        except requests.exceptions.ConnectionError:
            print(f"[ОШИБКА] Бэкенд игры не запущен на {self.base_url}! Сначала запусти main.py.")
            return {}

        game_over = False
        step_counter = 0
        trajectory_log = []
        start_time = datetime.now()

        while not game_over:
            state_res = requests.get(f"{self.base_url}/state")
            if state_res.status_code != 200:
                print(f"[ОШИБКА] Не удалось получить стейт на шаге {step_counter}")
                break
                
            state = state_res.json()
            game_over = state.get("game_over", False)
            
            if game_over:
                break

            curr_lvl = state.get("current_level") or state.get("level") or state.get("map", {}).get("level", "??")
            curr_rm = state.get("current_room") or state.get("room") or state.get("map", {}).get("room_id", "??")
            # ---------------------------------------------------------------------

            agent_decision = agent_brain_callback(state)
            action_type = agent_decision.get("action")
            
            print(f"[DEBUG] Решение нейронки: {agent_decision}")
            # -----------------------------------------------------
            
            if not action_type:
                action_type = "end_turn"

            step_counter += 1
            action_message = ""
            
            if action_type == "move":
                res = requests.post(f"{self.base_url}/action/move", json={"direction": agent_decision["direction"]})
                action_message = res.json().get("message", res.json().get("error", ""))
            elif action_type == "attack":
                res = requests.post(f"{self.base_url}/action/move", json={"direction": agent_decision["direction"]})
                action_message = res.json().get("message", res.json().get("error", ""))
            elif action_type == "use_skill":
                res = requests.post(f"{self.base_url}/action/use_skill", json={
                    "skill_id": agent_decision["skill_id"],
                    "target_x": agent_decision["target_x"],
                    "target_y": agent_decision["target_y"]
                })
                action_message = res.json().get("message", res.json().get("error", ""))
            elif action_type == "end_turn":
                res = requests.post(f"{self.base_url}/end_turn")
                action_message = res.json().get("message", "Ход завершен")

            step_log = {
                "step": step_counter,
                "turn": state.get("turn"),
                "current_level": curr_lvl,
                "current_room": curr_rm,
                "player_hp": state["player"]["hp"] if state.get("player") else 0,
                "player_ap": state["player"]["ap"] if state.get("player") else 0,
                "player_fury": state["player"]["fury"] if state.get("player") else 0,
                "action_selected": agent_decision,
                "execution_result": action_message
            }
            trajectory_log.append(step_log)
            print(f"Шаг {step_counter} [Ур:{curr_lvl} Комн:{curr_rm}]: {action_message}")

        end_time = datetime.now()
        final_state = requests.get(f"{self.base_url}/state").json()
        
        evaluation_results = {
            "metadata": {
                "agent_id": agent_id,
                "seed": seed,
                "timestamp": end_time.isoformat(),
                "duration_seconds": (end_time - start_time).total_seconds()
            },
            "metrics": {
                "victory": final_state.get("victory", False),
                "game_over": final_state.get("game_over", True),
                "total_steps_executed": step_counter,
                "total_game_turns": final_state.get("turn", 0),
                "reached_level": final_state.get("current_level", 1),
                "reached_room": final_state.get("current_room", 1),
                "final_player_hp": final_state["player"]["hp"] if final_state.get("player") else 0,
                "remaining_mobs_count": len(final_state.get("mobs", []))
            },
            "trajectory": trajectory_log
        }
        
        log_filename = f"eval_{agent_id}_seed_{seed}.json"
        with open(log_filename, "w", encoding="utf-8") as f:
            json.dump(evaluation_results, f, indent=4, ensure_ascii=False)
            
        print(f"=== Сессия завершена! Лог сохранен в файл: {log_filename} ===\n")
        return evaluation_results


def llm_agent_brain(state):
    try:
        response = requests.post(f"{AGENT_URL}/decide", json=state, timeout=30)
        if response.status_code == 200:
            return response.json()
    except requests.exceptions.RequestException:
        print(f"[ПРЕДУПРЕЖДЕНИЕ] Не удалось связаться с LLM-агентом по адресу {AGENT_URL}, передаю ход.")
    
    return {"action": "end_turn"}


if __name__ == "__main__":
    evaluator = GameEvaluator()
    evaluator.run_session(
        agent_id="Main_LLM_Agent", 
        agent_brain_callback=llm_agent_brain, 
        seed=DEFAULT_SEED
    )