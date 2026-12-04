import pygame
from config.settings import WIDTH, HEIGHT, BG, WHITE, YELLOW, GRAY, DARK_GRAY
from core.game_state import GameState
from core.difficulty import calculate_pp

game_state = GameState()
MAX_VISIBLE_MAPS = 12 # Reduce if future errors happen

# Update pp estimate, seperated from draw menu to save on ressources
def update_pp_estimates(game_state):
    if not game_state.beatmaps:
        game_state.pp_estimates = []
        return

    beatmap = game_state.beatmaps[game_state.selected_map]
    speed = game_state.settings["speed_modifier"]
    difficulty = game_state.settings["difficulty_modifier"]
    hidden = game_state.settings["hidden_modifier"]

    cache_key = (game_state.selected_map, speed, difficulty, hidden)
    if cache_key == game_state.pp_cache_key:
        return

    # Accuracy presets
    accuracies = [100, 99, 97.5, 95, 90]
    game_state.pp_estimates = [
        (
            acc,
            calculate_pp(
                game_state,
                beatmap["difficulty"],
                acc,
                beatmap["length"],
                beatmap["od"],
                True
            )
        )
        for acc in accuracies
    ]
    game_state.pp_cache_key = cache_key

def draw_menu(screen, renderer, game_state):
    update_pp_estimates(game_state)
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

        # PP Estimates
        if game_state.beatmaps and game_state.settings["show_rating"]:
            update_pp_estimates(game_state)

            pp_font = pygame.font.SysFont("Arial", 16)

            pp_y = HEIGHT - 60

            total_width = 0
            rendered_values = []

            for acc, pp in game_state.pp_estimates:
                text = pp_font.render(
                    f"{acc:g}%: {pp:.0f}pp",
                    True,
                    GRAY
                )

                rendered_values.append(text)
                total_width += text.get_width()

            # Spacing between estimates
            spacing = 25
            total_width += spacing * (len(rendered_values) - 1)

            x = (WIDTH - total_width) // 2

            for text in rendered_values:
                screen.blit(text, (x, pp_y))
                x += text.get_width() + spacing