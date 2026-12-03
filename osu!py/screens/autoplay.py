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
}


OPTIONS = [
    ("min_od", "Minimum OD", 0.1),
    ("max_od", "Maximum OD", 0.1),
    ("min_difficulty", "Minimum Stars", 0.25),
    ("max_difficulty", "Maximum Stars", 0.25),
    ("min_length", "Minimum Length", 100),
    ("max_length", "Maximum Length", 100),
    ("min_speed", "Minimum Speed", 0.05),
    ("max_speed", "Maximum Speed", 0.05),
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

    for i, (key, name, _) in enumerate(OPTIONS):
        y = 130 + i * 36

        color = YELLOW if i == selected else WHITE

        pygame.draw.rect(
            screen,
            (55, 85, 120) if i == selected else DARK_GRAY,
            (WIDTH // 2 - 180, y, 360, 32),
            border_radius=5
        )

        label = renderer.font.render(name, True, color)

        value_text = (
            input_text
            if editing and i == selected
            else str(config[key])
        )

        if editing and i == selected:
            value_text = input_text + "_"
            value_color = YELLOW
        else:
            value_text = str(config[key])
            value_color = color

        value = renderer.font.render(
            value_text, True, value_color
        )

        screen.blit(label, (WIDTH // 2 - 165, y + 5))
        screen.blit(value, (WIDTH // 2 + 100, y + 5))

    random_text = renderer.font.render(
        f"Random order: {'ON' if config['random_order'] else 'OFF'} (R)",
        True,
        YELLOW
    )

    screen.blit(
        random_text,
        (WIDTH // 2 - random_text.get_width() // 2, 425)
    )

    loop_text = renderer.font.render(
        f"Loop playlist: {'ON' if config['loop'] else 'OFF'} (L)",
        True,
        YELLOW
    )

    screen.blit(
        loop_text,
        (WIDTH // 2 - loop_text.get_width() // 2, 455)
    )

    hint = renderer.small_font.render(
        "UP/DOWN: Select | LEFT/RIGHT: Adjust | ENTER: Edit/Save | SPACE: Start | ESC: Back",
        True,
        GRAY
    )

    screen.blit(
        hint,
        (WIDTH // 2 - hint.get_width() // 2, HEIGHT - 30)
    )


def handle_autoplay_event(event, config, selected, editing, input_text):
    # Modern mouse wheel events
    if event.type == pygame.MOUSEWHEEL:
        if not editing:
            selected = (selected - event.y) % len(OPTIONS)

        return None, selected, editing, input_text

    # Older pygame mouse wheel events
    if event.type == pygame.MOUSEBUTTONDOWN:
        if not editing:
            if event.button == 4:
                selected = (selected - 1) % len(OPTIONS)
            elif event.button == 5:
                selected = (selected + 1) % len(OPTIONS)

        return None, selected, editing, input_text

    if event.type != pygame.KEYDOWN:
        return None, selected, editing, input_text


    # Currently editing a value
    if editing:
        key, _, step = OPTIONS[selected]

        if event.key == pygame.K_RETURN:
            try:
                value = float(input_text)

                if key in ("min_length", "max_length"):
                    value = int(value)
                else:
                    value = round(value, 2)

                if value < 0:
                    return None, selected, False, ""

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

        return None, selected, editing, input_text

    # Normal menu navigation
    if event.key == pygame.K_ESCAPE:
        return "back", selected, editing, input_text

    elif event.key == pygame.K_UP:
        selected = (selected - 1) % len(OPTIONS)

    elif event.key == pygame.K_DOWN:
        selected = (selected + 1) % len(OPTIONS)

    elif event.key in (pygame.K_LEFT, pygame.K_RIGHT):
        key, _, step = OPTIONS[selected]

        direction = -1 if event.key == pygame.K_LEFT else 1

        value = config[key] + direction * step

        if key in ("min_length", "max_length"):
            value = int(value)
        else:
            value = round(value, 2)

        config[key] = max(0, value)

    elif event.key == pygame.K_RETURN:
        key, _, _ = OPTIONS[selected]
        editing = True
        input_text = str(config[key])

    elif event.key == pygame.K_r:
        config["random_order"] = not config["random_order"]

    elif event.key == pygame.K_l:
        config["loop"] = not config["loop"]

    elif event.key == pygame.K_SPACE:
        return "start", selected, editing, input_text

    return None, selected, editing, input_text