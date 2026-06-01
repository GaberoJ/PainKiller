import asyncio
import logging
import json
from dataclasses import dataclass
from typing import List, Dict, Any

logger = logging.getLogger(__name__)


@dataclass
class GameStats:
    steps: int = 0
    tokens_used: int = 0
    victory: bool = False
    final_hp: int = 0
    final_sin: int = 0
    final_turn: int = 0
    tool_calls: int = 0
    errors: int = 0


class AgentLoop:
    def __init__(
        self,
        mcp_client,
        llm_client,
        max_steps,
        max_tokens,
        retry_attempts,
        retry_backoff,
    ):
        self.mcp_client = mcp_client
        self.llm_client = llm_client

        self.max_steps = max_steps
        self.max_tokens = max_tokens

        self.retry_attempts = retry_attempts
        self.retry_backoff = retry_backoff

        self.stats = GameStats()
        self.tool_calls_log: List[Dict[str, Any]] = []

        self.action_history = []
        self.max_repeated_actions = 5

        self.visited_cells = set()

    async def safe_call_tool(self, name, arguments):
        for attempt in range(1, self.retry_attempts + 1):
            try:
                return await self.mcp_client.call_tool(
                    name,
                    arguments
                )

            except Exception as e:
                logger.error(
                    f"Tool call failed "
                    f"(attempt {attempt}/{self.retry_attempts}): {e}"
                )

                if attempt < self.retry_attempts:
                    await asyncio.sleep(self.retry_backoff)

        logger.error(
            f"All retry attempts failed for tool '{name}'. "
            f"Skipping turn."
        )

        return None

    def _create_prompt(self, player_state: dict, game_map: dict) -> str:
        """Create prompt for LLM"""
        
        mobs_info = ""
        for mob in game_map.get("mobs", [])[:5]:
            pos = mob.get("position", {'x': 0, 'y': 0})
            mobs_info += f"  - Mob {mob['id']}: {mob.get('type', 'unknown')} at ({pos['x']}, {pos['y']}), HP={mob.get('hp', '?')}/{mob.get('max_hp', '?')}\n"
        
        inventory_str = ", ".join([item.get('name', 'unknown') for item in player_state.get('inventory', [])])
        if not inventory_str:
            inventory_str = "(empty)"

        explored_count = len(self.visited_cells)
        
        prompt = f"""You are a player in a roguelike dungeon. Your goal is to survive and defeat all enemies.

Tactical Memory:
- You have already explored {explored_count} unique tiles in this dungeon. 
- Avoid aimlessly pacing back and forth on already visited tiles unless necessary to fight or escape. 

Current State:
- HP: {player_state.get('hp', 0)}/{player_state.get('max_hp', 0)}
- Armor: {player_state.get('armor', 0)}
- Fury: {player_state.get('fury', 0)}/{player_state.get('max_fury', 0)}
- Sin: {player_state.get('sin', 0)}
- Position: ({player_state.get('position', {'x': 0, 'y': 0})['x']}, {player_state.get('position', {'x': 0, 'y': 0})['y']})
- Inventory: {inventory_str}

Map:
- Size: {game_map.get('width', 0)}x{game_map.get('height', 0)}
- Enemies: {mobs_info if mobs_info else "  (none visible)"}

Available Actions:
- move_player(direction) - up/down/left/right
- attack_mob(mob_id) - basic attack
- defend() - gain armor until next turn
- skip_turn() - rest and recover HP

Analyze the situation and choose the best tactical action to maximize your survival.
"""
        return prompt
    
    def _get_smart_fallback(self, player_state: dict, game_map: dict) -> dict:
        """Calculate a safe action without LLM if it fails"""
        current_hp = player_state.get("hp", 100)
        max_hp = player_state.get("max_hp", 100)
        
        # Если здоровья мало — защищаемся
        if (current_hp / max_hp) < 0.3:
            return {"action": "defend"}
        
        # Если видим мобов — бьем первого
        mobs = game_map.get("mobs", [])
        if mobs:
            return {"action": "attack_mob", "mob_id": mobs[0].get("id", 1)}
            
        # В любой другой ситуации просто отдыхаем
        return {"action": "skip_turn"}
        
    def _unwrap_mcp_result(self, mcp_response: Any) -> dict:
        """Unwrap standard MCP tool tool_call response content"""
        if not mcp_response or not isinstance(mcp_response, dict):
            return {}
        
        if "content" in mcp_response and isinstance(mcp_response["content"], list):
            for block in mcp_response["content"]:
                if block.get("type") == "text":
                    try:
                        return json.loads(block.get("text", "{}"))
                    except json.JSONDecodeError:
                        logger.error(f"Failed to parse inner text as JSON: {block.get('text')}")
                        return {}
        
        return mcp_response

    async def _execute_action(self, action: dict) -> dict:
        """Execute action through MCP tools"""
        
        action_type = action.get("action")
        
        if action_type == "move_player":
            return await self.safe_call_tool("move_player", {
                "direction": action.get("direction", "up")
            })
        
        elif action_type == "attack_mob":
            return await self.safe_call_tool("attack_mob", {
                "mob_id": action.get("mob_id", 1)
            })
        
        elif action_type == "defend":
            return await self.safe_call_tool("defend", {})
        
        elif action_type == "skip_turn":
            return await self.safe_call_tool("skip_turn", {})
        
        elif action_type == "use_skill":
            return await self.safe_call_tool("use_skill", {
                "skill_id": action.get("skill_id", 1),
                "target_x": action.get("target_x", 0),
                "target_y": action.get("target_y", 0)
            })
        
        elif action_type == "use_item":
            return await self.safe_call_tool("use_item", {
                "item_id": action.get("item_id", 1)
            })
        
        else:
            raise ValueError(f"Unknown action: {action_type}")

    def _estimate_tokens(self, text: str) -> int:
        """Estimate tokens (1 word ≈ 1.3 tokens)"""
        return max(1, int(len(text.split()) * 1.3))
    
    def _log_eval_step(self, player_state: dict, game_map: dict, action: dict, step_num: int):
        """Сохраняет каждый шаг в лог-файл для последующего анализа (Eval)"""
        import time
        eval_entry = {
            "timestamp": time.time(),
            "step": step_num,
            "observation": {
                "player": player_state,
                "map": game_map
            },
            "selected_action": action
        }
        
        try:
            with open("agent_eval_history.jsonl", "a", encoding="utf-8") as f:
                f.write(json.dumps(eval_entry, ensure_ascii=False) + "\n")
        except Exception as e:
            logger.error(f"Failed to write eval log: {e}")

    async def run(self) -> GameStats:
        """Run one game from start to finish"""
        
        logger.info("Starting game...")
        self.stats = GameStats()
        self.tool_calls_log = []
        
        try:
            tools = await self.safe_call_tool("tools/list", {})
            if tools is None:
                logger.warning("Could not get tools list")
                return self.stats
            
            while (
                self.stats.steps < self.max_steps
                and self.stats.tokens_used < self.max_tokens
            ):
                raw_player_state = await self.safe_call_tool(
                    "get_player_state",
                    {}
                )

                player_state = self._unwrap_mcp_result(raw_player_state)
                
                if not player_state:
                    self.stats.steps += 1
                    self.stats.errors += 1
                    continue
                pos = player_state.get('position', {'x': 0, 'y': 0})
                self.visited_cells.add((pos.get('x', 0), pos.get('y', 0)))

                if player_state.get("hp", 0) <= 0:
                    logger.info("Player died")
                    self.stats.victory = False
                    self.stats.final_hp = 0
                    break

                raw_game_map = await self.safe_call_tool(
                    "get_map",
                    {}
                )
                game_map = self._unwrap_mcp_result(raw_game_map)

                if not game_map:
                    self.stats.steps += 1
                    self.stats.errors += 1
                    continue
                
                mobs = game_map.get("mobs", [])
                if not mobs:
                    logger.info("All mobs defeated - VICTORY!")
                    self.stats.victory = True
                    self.stats.final_hp = player_state.get("hp", 0)
                    break

                tokens_used = 100
                try:
                    prompt = self._create_prompt(player_state, game_map)
                    action = self.llm_client.call(prompt, max_tokens=500)
                    tokens_used = self._estimate_tokens(prompt + json.dumps(action))
                    # self._log_eval_step(player_state, game_map, action, self.stats.steps)

                    action_str = json.dumps(action, sort_keys=True)
                    self.action_history.append(action_str)
                    if len(self.action_history) > self.max_repeated_actions:
                        self.action_history.pop(0)
                    
                    if len(self.action_history) == self.max_repeated_actions and len(set(self.action_history)) == 1:
                        logger.warning(f"Loop detected! LLM is stuck repeating: {action}. Forcing random fallback.")
                        action = self._get_smart_fallback(player_state, game_map)
                        self.action_history.clear()

                except Exception as e:
                    logger.warning(f"LLM error: {e}. Switching to smart fallback.")
                    self.stats.errors += 1
                    action = self._get_smart_fallback(player_state, game_map)

                try:
                    result = await self._execute_action(action)
                    
                    self.tool_calls_log.append({
                        "step": self.stats.steps,
                        "action": action,
                        "result": result
                    })
                    logger.info(
                        f"[STEP {self.stats.steps + 1}] "
                        f"action={action.get('action')} "
                        f"result={result}"
                    )

                except Exception as e:
                    logger.warning(f"Action execution error: {e}")
                    self.stats.errors += 1

                self.stats.steps += 1
                self.stats.tokens_used += tokens_used
                self.stats.tool_calls += 1
                self.stats.final_hp = player_state.get("hp", 0)
                self.stats.final_sin = player_state.get("sin", 0)
                self.stats.final_turn = game_map.get("turn_count", 0)

                if self.stats.steps % 10 == 0:
                    logger.info(f"Step {self.stats.steps}: HP={self.stats.final_hp}, Sin={self.stats.final_sin}")

            if self.stats.steps >= self.max_steps:
                logger.warning(f"Max steps exceeded ({self.max_steps})")
                self.stats.victory = False

            if self.stats.tokens_used >= self.max_tokens:
                logger.warning(f"Max tokens exceeded ({self.max_tokens})")
                self.stats.victory = False

        except Exception as e:
            logger.error(f"Unexpected error in game loop: {e}", exc_info=True)
            self.stats.errors += 1

        logger.info(
            f"Game ended: Victory={self.stats.victory}, "
            f"Steps={self.stats.steps}, Tokens={self.stats.tokens_used}, "
            f"Errors={self.stats.errors}"
        )

        return self.stats