import pygame
from config.settings import WIDTH, BG, WHITE, YELLOW, GRAY, DARK_GRAY
from core.game_state import GameState
from core.beatmap import get_difficulty

game_state = GameState()
MAX_VISIBLE_MAPS = 12 # Reduce if future errors happen
saved_difficulties = []

def save_difficuty(beatmaps):
    if saved_difficulties == []:
        for i in range(len(beatmaps)):
            saved_difficulties.append([beatmaps[i], get_difficulty(beatmaps[i])]) # [name, difficulty]

def draw_menu(screen, renderer, game_state):
    screen.fill(BG)
    speedModifier = game_state.settings["speed_modifier"]

    title = renderer.title_font.render("SONG SELECT", True, WHITE)
    screen.blit(title, (WIDTH // 2 - title.get_width() // 2, 35))

    subtitle = renderer.small_font.render(f"Select a beatmap [{speedModifier:.2f}x]", True, GRAY)
    screen.blit(subtitle, (WIDTH // 2 - subtitle.get_width() // 2, 85))

    list_rect = pygame.Rect(100, 130, 568, 350)

    pygame.draw.rect(screen, DARK_GRAY, list_rect, border_radius=8)
    pygame.draw.rect(screen, GRAY, list_rect, 2, border_radius=8)

    if not game_state.beatmaps:
        text = renderer.font.render("No beatmaps found!", True, YELLOW)
        screen.blit(text, (WIDTH // 2 - text.get_width() // 2, 280))

    else:
        for i in range(
            game_state.scroll_offset,
            min(
                game_state.scroll_offset + MAX_VISIBLE_MAPS,
                len(game_state.beatmaps)
            )
        ):
            beatmap = game_state.beatmaps[i]

            relative_index = i - game_state.scroll_offset
            y = 145 + relative_index * 27

            if i == game_state.selected_map:
                pygame.draw.rect(
                    screen,
                    (55, 85, 120),
                    (110, y, 548, 24),
                    border_radius=4
                )
                color = YELLOW
            else:
                color = WHITE

            map_name = beatmap["name"]

            if game_state.settings["show_rating"]:
                difficulty = f"{beatmap['difficulty']:.2f}* - "
            else:
                difficulty = ""

            # Use a smaller font for the beatmap list
            map_font = pygame.font.SysFont("Arial", 19, bold=False)

            # Keep the text within the available width
            max_width = 515
            full_name = f"{difficulty}{map_name}"

            while map_font.size(full_name)[0] > max_width and len(map_name) > 3:
                map_name = map_name[:-1]
                full_name = f"{difficulty}{map_name.rstrip()}..."

            text = map_font.render(full_name, True, color)
            screen.blit(text, (125, y + 2))