import pygame
from config.settings import WIDTH, HEIGHT, BG, WHITE, YELLOW, GRAY, DARK_GRAY


AUTOPLAY_DEFAULTS = {
    "enabled": True,
    "min_length": 1,
    "max_length": 999999,
    "min_od": 0,
    "max_od": 999,
    "min_difficulty": 0,
    "max_difficulty": 999,
    "min_speed": 1,
    "max_speed": 1,
    "random_order": True,
    "loop": False,
    "allow_ez": True,
    "allow_nm": True,
    "allow_hr": True,
    "allow_hd": True
}


OPTIONS = [
    ("min_od", "Minimum OD", 0.1, "number"),
    ("max_od", "Maximum OD", 0.1, "number"),
    ("min_difficulty", "Minimum Stars", 0.25, "number"),
    ("max_difficulty", "Maximum Stars", 0.25, "number"),
    ("min_length", "Minimum Length", 100, "number"),
    ("max_length", "Maximum Length", 100, "number"),
    ("min_speed", "Minimum Speed", 0.05, "number"),
    ("max_speed", "Maximum Speed", 0.05, "number"),

    ("allow_ez", "Allow Easy (EZ)", 0, "toggle"),
    ("allow_nm", "Allow No Mod (NM)", 0, "toggle"),
    ("allow_hr", "Allow Hard Rock (HR)", 0, "toggle"),
    ("allow_hd", "Allow Hidden (HD)", 0, "toggle"),
]


editing = False
input_text = ""


def draw_autoplay_menu(screen, renderer, config, selected, editing, input_text):
    screen.fill(BG)

    title = renderer.title_font.render(
        "AUTOPLAY CONFIGURATION", True, WHITE
    )

    screen.blit(
        title,
        (WIDTH // 2 - title.get_width() // 2, 35)
    )

    row_start = 95
    row_spacing = 29

    for i, (key, name, _, option_type) in enumerate(OPTIONS):
        y = row_start + i * row_spacing
        color = YELLOW if i == selected else WHITE

        pygame.draw.rect(
            screen,
            (55, 85, 120) if i == selected else DARK_GRAY,
            (WIDTH // 2 - 180, y, 360, 26),
            border_radius=5
        )

        label = renderer.font.render(name, True, color)

        if editing and i == selected:
            value_text = input_text + "_"
            value_color = YELLOW
        elif option_type == "toggle":
            value_text = "ON" if config[key] else "OFF"
            value_color = color
        else:
            value_text = str(config[key])
            value_color = color

        value = renderer.font.render(
            value_text, True, value_color
        )

        screen.blit(label, (WIDTH // 2 - 165, y + 2))
        screen.blit(value, (WIDTH // 2 + 100, y + 2))

    footer_y = row_start + len(OPTIONS) * row_spacing + 10

    random_text = renderer.font.render(
        f"Random order: {'ON' if config['random_order'] else 'OFF'} (Z)",
        True,
        YELLOW
    )

    screen.blit(
        random_text,
        (WIDTH // 2 - random_text.get_width() // 2, footer_y)
    )

    loop_text = renderer.font.render(
        f"Loop playlist: {'ON' if config['loop'] else 'OFF'} (X)",
        True,
        YELLOW
    )

    screen.blit(
        loop_text,
        (WIDTH // 2 - loop_text.get_width() // 2, footer_y + 30)
    )

    hint = renderer.small_font.render(
        "UP/DOWN: Select | LEFT/RIGHT: Adjust | ENTER: Toggle/Edit | SPACE: Start | ESC: Back",
        True,
        GRAY
    )

    screen.blit(
        hint,
        (WIDTH // 2 - hint.get_width() // 2, HEIGHT - 30)
    )


def handle_autoplay_event(event, config, selected, editing, input_text):

    if event.type == pygame.MOUSEWHEEL:
        if not editing:
            selected = (selected - event.y) % len(OPTIONS)

        return None, selected, editing, input_text

    if event.type == pygame.MOUSEBUTTONDOWN:
        if not editing:
            if event.button == 4:
                selected = (selected - 1) % len(OPTIONS)
            elif event.button == 5:
                selected = (selected + 1) % len(OPTIONS)

        return None, selected, editing, input_text

    if event.type != pygame.KEYDOWN:
        return None, selected, editing, input_text

    key, _, step, option_type = OPTIONS[selected]

    # Numeric editing
    if editing:

        if event.key == pygame.K_RETURN:
            try:
                value = float(input_text)

                if key in ("min_length", "max_length"):
                    value = int(value)
                else:
                    value = round(value, 2)

                if value >= 0:
                    config[key] = value

            except ValueError:
                pass

            return None, selected, False, ""

        elif event.key == pygame.K_ESCAPE:
            return None, selected, False, ""

        elif event.key == pygame.K_BACKSPACE:
            return None, selected, editing, input_text[:-1]

        elif event.key == pygame.K_PERIOD:
            if key not in ("min_length", "max_length"):
                if "." not in input_text:
                    input_text += "."

            return None, selected, editing, input_text

        elif event.unicode.isdigit():
            input_text += event.unicode

        return None, selected, editing, input_text

    # Normal navigation
    if event.key == pygame.K_ESCAPE:
        return "back", selected, editing, input_text

    elif event.key == pygame.K_UP:
        selected = (selected - 1) % len(OPTIONS)

    elif event.key == pygame.K_DOWN:
        selected = (selected + 1) % len(OPTIONS)

    # Adjust or toggle
    elif event.key in (pygame.K_LEFT, pygame.K_RIGHT):

        if option_type == "toggle":
            config[key] = not config[key]

        else:
            direction = -1 if event.key == pygame.K_LEFT else 1

            value = config[key] + direction * step

            if key in ("min_length", "max_length"):
                value = int(value)
            else:
                value = round(value, 2)

            config[key] = max(0, value)

    elif event.key == pygame.K_RETURN:

        if option_type == "toggle":
            config[key] = not config[key]

        else:
            editing = True
            input_text = str(config[key])

    elif event.key == pygame.K_z:
        config["random_order"] = not config["random_order"]

    elif event.key == pygame.K_x:
        config["loop"] = not config["loop"]

    elif event.key == pygame.K_SPACE:
        return "start", selected, editing, input_text

    return None, selected, editing, input_text