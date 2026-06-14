import pygame
import sys
from constants import *

# ------------------------------------------------------------
# Button class
# ------------------------------------------------------------
class Button:
    def __init__(self, rect, text, color, hover_color, font, callback, args=()):
        self.rect = pygame.Rect(rect)
        self.text = text
        self.color = color
        self.hover_color = hover_color
        self.font = font
        self.callback = callback
        self.args = args
        self.hovered = False

    def draw(self, screen):
        color = self.hover_color if self.hovered else self.color
        pygame.draw.rect(screen, color, self.rect, border_radius=8)
        pygame.draw.rect(screen, (200, 200, 200), self.rect, 2, border_radius=8)
        text_surf = self.font.render(self.text, True, (255, 255, 255))
        text_rect = text_surf.get_rect(center=self.rect.center)
        screen.blit(text_surf, text_rect)

    def handle_event(self, event):
        if event.type == pygame.MOUSEMOTION:
            self.hovered = self.rect.collidepoint(event.pos)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.hovered:
                self.callback(*self.args)
                return True
        return False

# ------------------------------------------------------------
# Main Menu
# ------------------------------------------------------------
class Menu:
    def __init__(self, screen, on_play, on_quit, on_shop, has_saved_game=False):
        self.screen = screen
        self.on_play = on_play
        self.on_quit = on_quit
        self.on_shop = on_shop
        self.has_saved_game = has_saved_game
        self.font = pygame.font.Font(None, FONT_SIZE_LARGE)
        self.buttons = []
        self._create_buttons()

    def _create_buttons(self):
        btn_w, btn_h = 300, 70
        center_x = (WINDOW_WIDTH - btn_w) // 2
        y_start = WINDOW_HEIGHT // 2 - 100
        play_text = "Новая игра" if not self.has_saved_game else "Вернуться в игру"
        self.buttons = [
            Button((center_x, y_start, btn_w, btn_h), play_text, (70, 130, 70), (100, 180, 100), self.font, self.on_play),
            Button((center_x, y_start + 100, btn_w, btn_h), "Магазин скиллов", (70, 70, 130), (100, 100, 200), self.font, self.on_shop),
            Button((center_x, y_start + 200, btn_w, btn_h), "Настройки", (100, 100, 100), (150, 150, 150), self.font, lambda: print("Настройки пока пусты")),
            Button((center_x, y_start + 300, btn_w, btn_h), "Выйти", (130, 70, 70), (200, 100, 100), self.font, self.on_quit),
        ]

    def update_has_saved_game(self, has_saved_game):
        """Обновить состояние сохранённой игры и текст кнопки"""
        self.has_saved_game = has_saved_game
        play_text = "Новая игра" if not self.has_saved_game else "Вернуться в игру"
        self.buttons[0].text = play_text

    def draw(self):
        self.screen.fill(COLORS["bg"])
        title = self.font.render("PAINKILLER: PAIN DOMAIN", True, (220, 180, 80))
        self.screen.blit(title, (WINDOW_WIDTH // 2 - title.get_width() // 2, 80))
        for btn in self.buttons:
            btn.draw(self.screen)

    def handle_event(self, event):
        for btn in self.buttons:
            if btn.handle_event(event):
                return True
        return False

# ------------------------------------------------------------
# Skill Choice Screen (shop or free upgrade)
# ------------------------------------------------------------
class SkillChoiceScreen:
    def __init__(self, screen, skills, title, is_shop, player_souls=0, on_select=None, on_cancel=None, renderer=None):
        self.screen = screen
        self.skills = skills
        self.title = title
        self.is_shop = is_shop
        self.player_souls = player_souls
        self.on_select = on_select
        self.on_cancel = on_cancel
        self.renderer = renderer
        self.font = pygame.font.Font(None, FONT_SIZE_NORMAL)
        self.font_large = pygame.font.Font(None, FONT_SIZE_LARGE)
        self.selected_index = None
        self.back_button = None
        self._calc_rects()

    def _calc_rects(self):
        self.card_rects = []
        card_w = 320
        card_h = 320
        spacing = 40
        total_width = len(self.skills) * card_w + (len(self.skills) - 1) * spacing
        start_x = (WINDOW_WIDTH - total_width) // 2
        y = 150
        for i in range(len(self.skills)):
            x = start_x + i * (card_w + spacing)
            self.card_rects.append(pygame.Rect(x, y, card_w, card_h))

        # Кнопка "Назад" внизу экрана
        btn_w, btn_h = 200, 50
        btn_x = (WINDOW_WIDTH - btn_w) // 2
        btn_y = WINDOW_HEIGHT - 80
        self.back_button = Button(
            (btn_x, btn_y, btn_w, btn_h),
            "Назад",
            (100, 100, 100),
            (150, 150, 150),
            self.font,
            self._on_back
        )

    def _on_back(self):
        if self.on_cancel:
            self.on_cancel()

    def draw(self):
        self.screen.fill((20, 20, 40))
        title_surf = self.font_large.render(self.title, True, (255, 200, 100))
        self.screen.blit(title_surf, (WINDOW_WIDTH // 2 - title_surf.get_width() // 2, 40))

        if self.is_shop:
            souls_surf = self.font.render(f"Твои души: {self.player_souls}", True, (255, 215, 0))
            self.screen.blit(souls_surf, (WINDOW_WIDTH - 220, 30))

        mouse_pos = pygame.mouse.get_pos()
        self.selected_index = None

        for idx, rect in enumerate(self.card_rects):
            skill = self.skills[idx]
            pygame.draw.rect(self.screen, (40, 40, 60), rect, border_radius=12)
            pygame.draw.rect(self.screen, (120, 120, 160), rect, 2, border_radius=12)

            icon = None
            if self.renderer:
                skill_id = skill.get("id")
                if skill_id:
                    icon = self.renderer.assets.get_sprite(f"skill_{skill_id}")
                if not icon:
                    skill_name = skill.get("name", "").lower().replace(" ", "_")
                    icon = self.renderer.assets.get_sprite(f"skill_{skill_name}")
            if icon:
                scaled_icon = pygame.transform.smoothscale(icon, (80, 80))
                self.screen.blit(scaled_icon, (rect.x + (rect.w - 80) // 2, rect.y + 20))
            else:
                # fallback: прямоугольник-заглушка
                pygame.draw.rect(self.screen, (80, 80, 100), (rect.x + rect.w // 2 - 40, rect.y + 20, 80, 80), border_radius=8)

            name = self.font.render(skill["name"], True, (255, 255, 200))
            self.screen.blit(name, (rect.x + 10, rect.y + 120))

            lines = self._wrap_text(skill["description"], self.font, rect.w - 20)
            for i, line in enumerate(lines[:4]):
                self.screen.blit(line, (rect.x + 10, rect.y + 155 + i * 24))

            if self.is_shop:
                price = skill.get("price", 50)
                price_text = f"Цена: {price}"
            else:
                price_text = "БЕСПЛАТНО"
            price_surf = self.font.render(price_text, True, (200, 200, 100))
            self.screen.blit(price_surf, (rect.x + 10, rect.y + rect.h - 45))

            btn_rect = pygame.Rect(rect.x + rect.w - 110, rect.y + rect.h - 45, 90, 35)
            pygame.draw.rect(self.screen, (70, 130, 70), btn_rect, border_radius=6)
            pygame.draw.rect(self.screen, (200, 200, 200), btn_rect, 1, border_radius=6)
            btn_text = self.font.render("Выбрать", True, (255, 255, 255))
            self.screen.blit(btn_text, (btn_rect.x + 12, btn_rect.y + 6))

            if btn_rect.collidepoint(mouse_pos):
                self.selected_index = idx

        # Рисуем кнопку "Назад"
        self.back_button.draw(self.screen)

    def _wrap_text(self, text, font, max_width):
        words = text.split(' ')
        lines = []
        current_line = []
        for w in words:
            test_line = ' '.join(current_line + [w])
            if font.size(test_line)[0] <= max_width:
                current_line.append(w)
            else:
                if current_line:
                    lines.append(font.render(' '.join(current_line), True, (220, 220, 220)))
                current_line = [w]
        if current_line:
            lines.append(font.render(' '.join(current_line), True, (220, 220, 220)))
        return lines

    def handle_event(self, event):
        if self.back_button.handle_event(event):
            return True
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.selected_index is not None:
                if self.on_select:
                    self.on_select(self.selected_index, self.skills[self.selected_index])
                return True
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            if self.on_cancel:
                self.on_cancel()
            return True
        return False

# ------------------------------------------------------------
# Cutscene player using VLC
# ------------------------------------------------------------
def play_cutscene(screen, video_path):
    """Проигрывает видео с помощью VLC в полноэкранном режиме."""
    try:
        import vlc
        import time
    except ImportError:
        print("VLC или python-vlc не установлены. Пропускаем катсцену.")
        return

    import os
    if not os.path.exists(video_path):
        print(f"Видео не найдено: {video_path}")
        return

    instance = vlc.Instance()
    player = instance.media_player_new()
    media = instance.media_new(video_path)
    player.set_media(media)
    player.set_fullscreen(True)
    player.play()

    while True:
        state = player.get_state()
        if state in (vlc.State.Ended, vlc.State.Error, vlc.State.Stopped):
            break
        time.sleep(0.5)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                player.stop()
                pygame.quit()
                sys.exit()
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                player.stop()
                return
    player.stop()