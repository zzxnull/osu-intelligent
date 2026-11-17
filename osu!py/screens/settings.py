import pygame

from config.settings import (WIDTH, BG, WHITE, YELLOW, GRAY, DARK_GRAY)

SETTINGS_OPTIONS = [
    ("Play Speed Modifier", "speed_modifier", 0.50, 2.00, 0.10),
    ("Show Star Rating", "show_rating", None, None, None),
    ("Circle Numbers", "circle_numbers", None, None, None),
    ("Follow Points", "follow_points", None, None, None),
    ("Pre-Song Delay", "pre_song_delay", 0, 5000, 500)
]


def draw_settings(screen, renderer, game_state):
    screen.fill(BG)

    title = renderer.title_font.render(
        "GAME SETTINGS", True, WHITE
    )
    screen.blit(
        title,
        (WIDTH // 2 - title.get_width() // 2, 35)
    )

    subtitle = renderer.small_font.render(
        "Customize your experience", True, GRAY
    )
    screen.blit(
        subtitle,
        (WIDTH // 2 - subtitle.get_width() // 2, 85)
    )

    # Settings container
    list_rect = pygame.Rect(100, 130, 568, 340)

    pygame.draw.rect(
        screen, DARK_GRAY, list_rect, border_radius=8
    )
    pygame.draw.rect(
        screen, GRAY, list_rect, 2, border_radius=8
    )

    selected = game_state.selected_setting

    for i, (name, key, minimum, maximum, step) in enumerate(
        SETTINGS_OPTIONS
    ):
        y = 145 + i * 48

        # Highlight selected setting
        if i == selected:
            pygame.draw.rect(
                screen,
                (55, 85, 120),
                (110, y, 548, 40),
                border_radius=5
            )
            color = YELLOW
        else:
            color = WHITE

        # Setting name
        label = renderer.font.render(name, True, color)
        screen.blit(label, (125, y + 7))

        # Setting value
        if key == "pre_song_delay":
            value = f"{game_state.settings[key] / 1000}s" # Milliseconds => seconds
        elif key == "speed_modifier":
            value = f"{game_state.settings[key]:.2f}x" # Force two decimal points and add 'x'. 0.80x
        else:
            value = game_state.settings[key]

        if isinstance(value, bool):
            value_text = "ON" if value else "OFF"
        else:
            value_text = str(value)

        # Value display
        value_surface = renderer.font.render(
            f"<  {value_text}  >", True, color
        )

        screen.blit(
            value_surface,
            (590 - value_surface.get_width() // 2, y + 7)
        )

    # Controls
    controls = [
        "SCROLL / UP & DOWN : Select setting",
        "LEFT / RIGHT : Change value",
        "ESC : Return to menu"
    ]

    for i, instruction in enumerate(controls):
        text = renderer.small_font.render(
            instruction, True, GRAY
        )

        screen.blit(
            text,
            (WIDTH // 2 - text.get_width() // 2, 485 + i * 22)
        )