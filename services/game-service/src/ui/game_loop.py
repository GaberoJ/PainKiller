import os
import time
import threading
import requests
import pygame
from dotenv import load_dotenv
from renderer import Renderer
from input_handler import InputHandler
from constants import *
from menu import Menu, SkillChoiceScreen, play_cutscene
import traceback
import random
import sys
from pathlib import Path
SRC_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SRC_DIR))
from map_generator import get_random_boss_skills


load_dotenv()

try:
    class GameUI:
        def __init__(self):
            self.renderer = Renderer(self)
            self.input_handler = InputHandler(self)
            self.state = {}
            self.ui_state = {"selected_skill": None, "message": "Connecting...", "action_log": []}
            self.running = False
            self.stop_refresh = False
            self.state_url = GAME_SERVICE_URL + "/state"
            self.state_lock = threading.Lock()
            self.animation_lock = threading.Lock()
            self.pending_state = None
            self.current_level = 1
            self.shop_skills = []

            # Menu and game state flags
            self.show_menu = True
            self.cutscene_played = False
            self.player_souls = 0
            self.menu = None
            self.skill_choice_screen = None
            self.game_active = False
            self.has_saved_game = False   # был ли запущен хоть раз забег (для текста кнопки)
            
            self.effects = []

        def load_initial_state(self):
            try:
                r = requests.get(self.state_url, timeout=2)
                if r.status_code == 200:
                    self.state = r.json()
                    self.ui_state["message"] = "State loaded"
                    if "player" in self.state:
                        self.player_souls = self.state["player"].get("souls", 0)
                    return
                self.ui_state["message"] = f"State failed: {r.status_code}"
            except Exception as e:
                self.ui_state["message"] = f"Could not load state: {e}"

            # Fallback dummy state
            self.state = {
                "map": {"width": GRID_WIDTH, "height": GRID_HEIGHT,
                        "walls": [[False] * GRID_WIDTH for _ in range(GRID_HEIGHT)]},
                "player": {"position": {"x": 1, "y": 1}, "hp": 10, "max_hp": 10, "fury": 0, "max_fury": 10, "sin": 0,
                        "skills": [], "inventory": []},
                "mobs": [],
                "items": []
            }

        def start_auto_refresh(self, interval=0.2):
            def loop():
                while not self.stop_refresh and self.running:
                    self.refresh_state()
                    time.sleep(interval)
            t = threading.Thread(target=loop, daemon=True)
            t.start()

        def refresh_state(self):
            if not self.running:
                return
            try:
                r = requests.get(self.state_url, timeout=2)
                if r.status_code == 200:
                    with self.state_lock:
                        if self.pending_state is not None:
                            self.state = self.pending_state
                            self.pending_state = None
                        else:
                            self.state = r.json()
                            if "current_level" in self.state:
                                self.current_level = self.state.get("current_level", 1)
                            if "player" in self.state:
                                self.player_souls = self.state["player"].get("souls", self.player_souls)
            except Exception as e:
                self.ui_state["message"] = f"State refresh failed: {e}"
                
        def add_effect(self, x: int, y: int):
            """Добавляет визуальный эффект в указанную клетку"""
            self.effects.append({
                "x": x,
                "y": y,
                "start_time": pygame.time.get_ticks(),
                "duration": EFFECT_DURATION
            })
            
        def get_affected_positions(self, center, pattern, width, height):
            cx, cy = center
            positions = []
            if pattern == "single":
                positions.append((cx, cy))
            elif pattern == "line_3":
                for dx in [-1, 0, 1]:
                    positions.append((cx + dx, cy))
            elif pattern == "circle_2":
                for dx in range(-2, 3):
                    for dy in range(-2, 3):
                        if abs(dx) + abs(dy) <= 2:
                            positions.append((cx + dx, cy + dy))
            elif pattern == "cross_3":
                for d in range(-3, 4):
                    positions.append((cx + d, cy))
                    positions.append((cx, cy + d))
            elif pattern == "3x3":
                for dx in range(-1, 2):
                    for dy in range(-1, 2):
                        positions.append((cx + dx, cy + dy))
            elif pattern == "line_4":
                for dx in range(-2, 3):
                    positions.append((cx + dx, cy))
            return [(x, y) for x, y in positions if 0 <= x < width and 0 <= y < height]
        
        def create_effects_for_action(self, endpoint: str, payload: dict, result: dict):
            """Создаёт эффекты для действия без изменения состояния бэкенда"""
            if endpoint == "attack":
                mob_id = payload.get("mob_id")
                if mob_id is not None:
                    for mob in self.state.get("mobs", []):
                        if mob.get("id") == mob_id:
                            pos = mob.get("position")
                            if isinstance(pos, dict):
                                x, y = pos.get("x"), pos.get("y")
                            else:
                                x, y = pos
                            self.add_effect(x, y)
                            break

            elif endpoint == "action/use_skill":
                skill_id = payload.get("skill_id")
                target_x = payload.get("target_x")
                target_y = payload.get("target_y")
                if skill_id is not None and target_x is not None and target_y is not None:
                    skills = self.state.get("player", {}).get("skills", [])
                    skill = next((s for s in skills if s.get("id") == skill_id), None)
                    if skill:
                        if skill_id == 2:
                            pos = self.state.get("player", {}).get("position")
                            if isinstance(pos, dict):
                                px, py = pos.get("x"), pos.get("y")
                            else:
                                px, py = pos

                            if target_x > px:
                                for i in range(3):
                                    self.add_effect(px + i, py)
                            elif target_x < px:
                                for i in range(3):
                                    self.add_effect(px - i, py)
                            elif target_y > py:
                                for i in range(3):
                                    self.add_effect(px, py + i)
                            elif target_y < py:
                                for i in range(3):
                                    self.add_effect(px, py - i)
                            return

                        if skill_id == 105:
                            # Начальная позиция игрока (до действия)
                            pos = self.state.get("player", {}).get("position")
                            if isinstance(pos, dict):
                                px, py = pos.get("x"), pos.get("y")
                            else:
                                px, py = pos
                            # Фактическая конечная позиция из результата действия
                            new_pos = result.get("new_position")
                            if not new_pos:
                                # fallback: используем target (если вдруг не пришло)
                                tx, ty = target_x, target_y
                            else:
                                if isinstance(new_pos, dict):
                                    tx, ty = new_pos.get("x"), new_pos.get("y")
                                else:
                                    tx, ty = new_pos
                            # Определяем направление
                            dx = 0
                            dy = 0
                            if tx > px:
                                dx = 1
                            elif tx < px:
                                dx = -1
                            elif ty > py:
                                dy = 1
                            elif ty < py:
                                dy = -1
                            # Если направление не определено (не должно случиться), выходим
                            if dx == 0 and dy == 0:
                                return
                            # Рисуем эффекты от (px+dx, py+dy) до (tx, ty) включительно
                            steps = max(abs(tx - px), abs(ty - py))
                            for i in range(1, steps):
                                x = px + dx * i
                                y = py + dy * i
                                self.add_effect(x, y)
                        else:
                            # Остальные скиллы используют стандартный паттерн
                            pattern = skill.get("aoe_pattern", "single")
                            map_data = self.state.get("map", {})
                            width = map_data.get("width", GRID_WIDTH)
                            height = map_data.get("height", GRID_HEIGHT)
                            positions = self.get_affected_positions((target_x, target_y), pattern, width, height)
                            for x, y in positions:
                                self.add_effect(x, y)

        def animate_mob_actions(self, actions):
            with self.animation_lock:
                temp_state = self.state.copy()
                temp_mobs = {m.get('id'): m.copy() for m in temp_state.get('mobs', []) if m}

                for act in actions:
                    if not self.running:
                        return

                    if act.get("action") == "move":
                        mob_id = act["mob_id"]
                        from_pos = act["from"]
                        to_pos = act["to"]

                        mob = None
                        for m in temp_state.get('mobs', []):
                            if m.get('id') == mob_id:
                                mob = m
                                break
                        if mob is None:
                            continue

                        steps = 2
                        for step in range(steps + 1):
                            for event in pygame.event.get():
                                if event.type == pygame.QUIT:
                                    self.running = False
                                    return
                            t = step / steps
                            rx = from_pos["x"] + (to_pos["x"] - from_pos["x"]) * t
                            ry = from_pos["y"] + (to_pos["y"] - from_pos["y"]) * t
                            mob["render_pos"] = (rx, ry)
                            self.renderer.render(temp_state, self.ui_state)
                            pygame.time.wait(5)

                        if "render_pos" in mob:
                            del mob["render_pos"]
                        mob["position"] = {"x": to_pos["x"], "y": to_pos["y"]}
                        self.ui_state.setdefault("action_log", []).append(
                            f"Enemy {mob_id} moved to {to_pos['x']},{to_pos['y']}")

                    elif act.get("action") == "attack":
                        if not self.running:
                            return
                        # Добавляем эффект на клетку игрока
                        player_pos = temp_state.get('player', {}).get('position')
                        if player_pos:
                            if isinstance(player_pos, dict):
                                px, py = player_pos.get('x'), player_pos.get('y')
                            else:
                                px, py = player_pos
                            self.add_effect(px, py)
                        self.ui_state.setdefault("action_log", []).append(
                            f"Enemy {act.get('mob_id')} attacked player for {act.get('damage')} damage")
                        if 'player_hp' in act:
                            temp_state['player']['hp'] = act['player_hp']
                        pygame.time.wait(100)
                    else:
                        if not self.running:
                            return
                        self.ui_state.setdefault("action_log", []).append(
                            f"Enemy {act.get('mob_id')} performed {act.get('action')}")

                try:
                    r = requests.get(self.state_url, timeout=2)
                    if r.status_code == 200:
                        with self.state_lock:
                            self.state = r.json()
                    else:
                        with self.state_lock:
                            self.state = temp_state
                except Exception:
                    with self.state_lock:
                        self.state = temp_state

                pygame.event.clear()
                time.sleep(0.05)

        def start_new_game(self):
            """Полностью новая игра (сброс)"""
            try:
                seed = int(os.getenv("SEED", 42))
                requests.post(f"{GAME_SERVICE_URL}/reset", json={"seed": seed})
                self.load_initial_state()
                self.shop_skills = self.get_shop_skills()
                if not self.cutscene_played:
                    self.cutscene_played = True
                    # play_cutscene(self.renderer.screen, "services/game-service/src/ui/assets/cutscene.mp4")
                self.game_active = True
                self.show_menu = False
                self.skill_choice_screen = None
                self.has_saved_game = True
                self.current_level = 1
                if self.menu:
                    self.menu.update_has_saved_game(True)
            except Exception as e:
                self.ui_state["message"] = f"Failed to start game: {e}"

        def resume_game(self):
            """Вернуться в текущую игру (без сброса)"""
            self.game_active = True
            self.show_menu = False
            self.skill_choice_screen = None

        def get_shop_skills(self):
            """Возвращает 3 случайных скилла для магазина"""
            all_skills = [
                {"id": 101, "name": "Круг покаяния",
                 "description": "Наносит 3 урона всем врагам в радиусе 2 клеток", "fury_cost": 3, "price": 50},
                {"id": 102, "name": "Взрыв скверны",
                 "description": "Взрыв 3x3, 8 урона в центре, 4 по краям", "fury_cost": 3, "price": 70},
                {"id": 103, "name": "Кровавая жатва", "description": "6 урона по кресту, +3 HP за убитого",
                 "fury_cost": 4, "price": 80},
                {"id": 104, "name": "Искупление", "description": "Восстанавливает 12 HP и снижает Грех на 3",
                 "fury_cost": 3, "price": 60},
                {"id": 105, "name": "Божественный рывок",
                 "description": "Рывок на 4 клетки по горизонтали или вертикали, 6 урона на пути, +1 броня",
                 "fury_cost": 2, "price": 70},
                {"id": 106, "name": "Шёпот греха", "description": "2 урона, враг атакует союзника в следующий ход",
                 "fury_cost": 2, "price": 60},
                {"id": 108, "name": "Призыв цепного духа", "description": "Призывает миньона (3 HP, 4 атаки) на 3 хода",
                 "fury_cost": 3, "price": 100},
            ]

            shuffled = random.sample(all_skills, min(3, len(all_skills)))

            for skill in shuffled:
                skill["icon"] = self.renderer.assets.get_sprite(f"skill_{skill['id']}")

            return shuffled

        def open_shop(self):
            if not self.shop_skills:
                self.shop_skills = self.get_shop_skills()

            self.skill_choice_screen = SkillChoiceScreen(
                self.renderer.screen,
                self.shop_skills,
                "Магазин скиллов",
                is_shop=True,
                player_souls=self.player_souls,
                on_select=self.on_skill_purchased,
                on_cancel=self.close_skill_choice,
                renderer=self.renderer
            )
            self.show_menu = False
            self.game_active = False

        def on_skill_purchased(self, idx, skill):
            if self.skill_choice_screen.is_shop:
                price = skill.get("price", 0)
                try:
                    response = requests.post(
                        f"{GAME_SERVICE_URL}/add_skill",
                        json={"skill_id": skill.get("id")}
                    )
                    if response.status_code == 200:
                        data = response.json()
                        self.ui_state["message"] = f"Куплен {skill['name']} за {price} душ"
                        self.refresh_state()
                    else:
                        error = response.json().get('detail', 'Unknown error')
                        self.ui_state["message"] = f"Ошибка: {error}"
                except Exception as e:
                    self.ui_state["message"] = f"Ошибка: {e}"
            else:
                try:
                    requests.post(f"{GAME_SERVICE_URL}/add_skill", json={"skill_id": skill.get("id")})
                    self.ui_state["message"] = f"Получен скилл: {skill['name']}"
                    self.refresh_state()
                except Exception as e:
                    self.ui_state["message"] = f"Ошибка: {e}"
            self.close_skill_choice()

        def close_skill_choice(self):
            self.skill_choice_screen = None
            self.show_menu = True
            self.game_active = False

        def show_free_skill_choice(self, skills):
            self.skill_choice_screen = SkillChoiceScreen(
                self.renderer.screen,
                skills,
                "Выберите новый скилл",
                is_shop=False,
                player_souls=0,
                on_select=self.on_skill_purchased,
                on_cancel=self.close_skill_choice,
                renderer=self.renderer
            )
            self.show_menu = False
            self.game_active = False

        def quit_game(self):
            self.running = False
            self.stop_refresh = True

        def run(self):
            self.running = True
            self.stop_refresh = False
            self.load_initial_state()
            self.menu = Menu(self.renderer.screen, self._on_play_click, self.quit_game, self.open_shop, self.has_saved_game)
            # qwe = 0
            while self.running:
                
                if self.show_menu:
                    for event in pygame.event.get():
                        if event.type == pygame.QUIT:
                            self.running = False
                        self.menu.handle_event(event)
                    self.menu.draw()
                    pygame.display.flip()
                    self.renderer.clock.tick(FPS)

                elif self.skill_choice_screen:
                    for event in pygame.event.get():
                        if event.type == pygame.QUIT:
                            self.running = False
                        else:
                            if self.skill_choice_screen:
                                self.skill_choice_screen.handle_event(event)
                                if self.skill_choice_screen is None:
                                    break
                    if self.skill_choice_screen:
                        self.skill_choice_screen.draw()
                    pygame.display.flip()
                    self.renderer.clock.tick(FPS)

                elif self.game_active:
                    # qwe += 1
                    # print(f"DEBUG: Game loop iteration {qwe}")
                    for event in pygame.event.get():
                        if event.type == pygame.QUIT:
                            self.stop_refresh = True
                            self.running = False
                        else:
                            self.input_handler.handle_event(event, self.ui_state, self.state)
                    self.refresh_state()
                    self.renderer.render(self.state, self.ui_state)

                    if self.state.get("game_over", False):
                        if self.state.get("victory", False):
                            self.ui_state["message"] = "ПОБЕДА! Вы прошли игру!"
                        else:
                            self.ui_state["message"] = "ВЫ УМЕРЛИ... Игра окончена."

                        self.renderer.render(self.state, self.ui_state)
                        pygame.display.flip()
                        pygame.time.wait(5000)

                        self.game_active = False
                        self.show_menu = True
                        self.has_saved_game = False
                        if self.menu:
                            self.menu.update_has_saved_game(False)

                        try:
                            seed = int(os.getenv("SEED", 42))
                            requests.post(f"{GAME_SERVICE_URL}/reset", json={"seed": seed})
                        except Exception:
                            pass

                        self.ui_state["message"] = "Connecting..."
                        self.ui_state["selected_skill"] = None
                        self.ui_state["action_log"] = []

                        continue

                    self.renderer.clock.tick(FPS)
                else:
                    self.show_menu = True

            self.stop_refresh = True
            self.renderer.quit()
            pygame.quit()

        def _on_play_click(self):
            """Обработчик нажатия на главную кнопку в меню"""
            if self.has_saved_game:
                self.resume_game()
            else:
                self.start_new_game()

        def check_boss_defeat(self, result: dict):
            """Проверяем, не убили ли мы босса"""
            if result.get("boss_defeated", False):
                level = result.get("current_level", 1)
                if level in [1, 2]:
                    current_skill_ids = [s.get("id") for s in self.state.get("player", {}).get("skills", [])]
                    shop_ids = [skill['id'] for skill in self.shop_skills] if self.shop_skills else []

                    free_skills = get_random_boss_skills(
                        count=2,
                        exclude_ids=current_skill_ids,
                        exclude_shop_ids=shop_ids
                    )
                    skills_for_choice = []
                    for skill in free_skills:
                        skills_for_choice.append({
                            "id": skill.id,
                            "name": skill.name,
                            "description": skill.description,
                            "fury_cost": skill.fury_cost,
                            "price": 0,
                            "icon": self.renderer.assets.get_sprite(f"skill_{skill.id}")
                        })

                    self.show_free_skill_choice(skills_for_choice)
                
    if __name__ == "__main__":
        try:
            ui = GameUI()
            ui.run()
        except Exception as e:
            traceback.print_exc()
            input("Нажмите Enter для выхода...")
except Exception as e:
    traceback.print_exc()
    input("Ошибка! Нажмите Enter...")
    raise