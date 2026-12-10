import math
import pygame
from config.settings import WIDTH, HEIGHT, SCALE, BG, WHITE, YELLOW, GRAY, DARK_GRAY, COMBO_COLORS
from graphics.cursor import draw_cursor
from core.timing import slider_position

def draw_follow_points(screen, obj_a, obj_b, current_time, approach_time):
    # Only draw follow points if both belong to the same combo sequence
    if obj_a["color_index"] != obj_b["color_index"]:
        return

    # Follow points appear when the next circle starts its approach window
    start_time = obj_b["time"] - approach_time
    end_time = obj_b["time"]

    if start_time <= current_time <= end_time:
        x1, y1 = obj_a["x"] * SCALE, obj_a["y"] * SCALE
        x2, y2 = obj_b["x"] * SCALE, obj_b["y"] * SCALE

        # Draw followpoints (circles of different combos will not have followpoints)
        pygame.draw.line(screen, DARK_GRAY, (x1, y1), (x2, y2), int(3 * SCALE))

# Render circle functions
def draw_circle(screen, renderer, obj, current_time, game_state):
    x = int(obj["x"])
    y = int(obj["y"])
    remaining = obj["time"] - current_time

    if remaining > game_state.approach_time or remaining < -game_state.hit_window[2]:
        return

    progress = 1 - max(0, remaining) / game_state.approach_time
    approach_radius = game_state.circle_radius * (1 + 2 * (1 - progress))

    # Hidden modifier
    hidden = game_state.settings["hidden_modifier"]
    
    if hidden:
        if progress < 0.4:
            # Fade in: 0% -> 100%
            opacity = progress / 0.4
        elif progress < 0.7:
            # Fade out: 100% -> 0%
            opacity = 1.0 - (progress - 0.4) / 0.3
        else:
            # Completely invisible
            opacity = 0.0
        alpha = int(opacity * 255)
    else:
        alpha = 255

    # Get combo color
    has_color = game_state.settings["circle_color"]
    base_color = [0, 0, 0]
    if has_color == True:
        base_color = COMBO_COLORS[obj["color_index"] % len(COMBO_COLORS)]

    # Transparent drawing surface
    overlay = pygame.Surface(screen.get_size(), pygame.SRCALPHA)

    # Approach circle
    if not hidden:
        if has_color == True:
            pygame.draw.circle(
                overlay, (*base_color, alpha),
                (int(x * SCALE), int(y * SCALE)),
                int(approach_radius * SCALE), 3
            )
        else:
            pygame.draw.circle(
                overlay, (*WHITE, alpha),
                (int(x * SCALE), int(y * SCALE)),
                int(approach_radius * SCALE), 3
            )

    # Outer border
    pygame.draw.circle(
        overlay, (*WHITE, alpha),
        (int(x * SCALE), int(y * SCALE)),
        int(game_state.circle_radius * SCALE + 2), 2
    )

    # Inner filled circle
    pygame.draw.circle(
        overlay, (*base_color, alpha),
        (int(x * SCALE), int(y * SCALE)),
        int(game_state.circle_radius * SCALE)
    )

    # Circle number
    if game_state.settings["circle_numbers"]:
        number_text = renderer.font.render(str(obj["combo_number"]), True, WHITE)
        target_size = int(game_state.circle_radius * SCALE * 0.4)

        if number_text.get_width() > 0:
            aspect = number_text.get_height() / number_text.get_width()
            new_w = max(12, int(target_size))
            new_h = max(12, int(new_w * aspect))
            scaled_number = pygame.transform.smoothscale(number_text, (new_w, new_h))
        else:
            scaled_number = number_text

        scaled_number.set_alpha(alpha)

        overlay.blit(
            scaled_number,
            (
                int(x * SCALE) - scaled_number.get_width() // 2,
                int(y * SCALE) - scaled_number.get_height() // 2
            )
        )

    screen.blit(overlay, (0, 0))

def draw_slider_ball(screen, obj, current_time, game_state):
    if not obj.get("started", False):
        return
    
    if not obj["time"] <= current_time <= obj["end_time"]:
        return

    x, y = slider_position(obj, current_time)

    position = (int(x * SCALE), int(y * SCALE))
    radius = int(game_state.circle_radius * SCALE)

    has_color = game_state.settings["circle_color"]
    color = [0, 0, 0]
    if has_color == True:
        color = COMBO_COLORS[obj["color_index"] % len(COMBO_COLORS)]

    pygame.draw.circle(screen, WHITE, position, radius)
    pygame.draw.circle(screen, color, position, max(1, radius - 3))

# Render slider functions
def draw_slider_track(screen, obj, game_state, current_time):
    start = (int(obj["x"] * SCALE), int(obj["y"] * SCALE))
    end = (int(obj["end_x"] * SCALE), int(obj["end_y"] * SCALE))


    has_color = game_state.settings["circle_color"]
    color = [0, 0, 0]
    if has_color == True:
        color = COMBO_COLORS[obj["color_index"] % len(COMBO_COLORS)]

    radius = int(game_state.circle_radius * SCALE)

    # Temporary transparent surface
    overlay = pygame.Surface(screen.get_size(), pygame.SRCALPHA)

    # Track opacity: 0 = invisible, 255 = opaque
    hidden = game_state.settings["hidden_modifier"]

    if hidden:
        remaining = obj["time"] - current_time
        progress = 1 - max(0, remaining) / game_state.approach_time
        if progress < 0.4:
            # Fade in: 0% -> 100%
            opacity = progress / 0.4
        elif progress < 0.7:
            # Fade out: 100% -> 0%
            opacity = 1.0 - (progress - 0.4) / 0.3
        else:
            # Completely invisible
            opacity = 0.0
        alpha = int(opacity * 255)
    else:
        alpha = 100

    # Outer border
    pygame.draw.line(overlay, (*WHITE, alpha), start, end, radius * 2)
    pygame.draw.circle(overlay, (*WHITE, alpha), start, radius)
    pygame.draw.circle(overlay, (*WHITE, alpha), end, radius)

    # Inner fill
    pygame.draw.line(overlay, (*color, alpha), start, end, max(1, radius * 2 - 4))
    pygame.draw.circle(overlay, (*color, alpha), start, max(1, radius - 2))
    pygame.draw.circle(overlay, (*color, alpha), end, max(1, radius - 2))

    screen.blit(overlay, (0, 0))
# UR bar to show hit timings
def draw_ur_bar(screen, renderer, game_state, current_real_ticks):
    # Bar configuration
    bar_width = 300
    bar_height = 6
    center_x = WIDTH // 2
    bar_y = HEIGHT - 20
    
    # Background track for the bar
    bar_rect = pygame.Rect(center_x - bar_width // 2, bar_y, bar_width, bar_height)
    pygame.draw.rect(screen, (30, 35, 45), bar_rect, border_radius=3)
    pygame.draw.rect(screen, GRAY, bar_rect, 1, border_radius=3)

    # Center marker (0ms exact hit line)
    pygame.draw.line(screen, WHITE, (center_x, bar_y - 2), (center_x, bar_y + bar_height + 2), 2)

    # Max range represented on the bar is ±100ms
    max_ms = 100.0

    # Draw individual recent hit ticks
    for signed_error, hit_tick_time in game_state.hit_errors:
        # Calculate how long ago this hit happened (fade out after 3 seconds)
        age = current_real_ticks - hit_tick_time
        if age > 3000:
            continue
        
        # Map signed error to X position on the bar
        # Clamp error between -max_ms and +max_ms
        clamped_error = max(-max_ms, min(max_ms, signed_error))
        offset_x = (clamped_error / max_ms) * (bar_width // 2)
        tick_x = center_x + int(offset_x)

        # Color coding: Green for great, blue for ok, yellow/red for meh/edge
        abs_err = abs(signed_error)
        if abs_err <= game_state.hit_window[0]:
            tick_color = (100, 220, 140)  # Green
        elif abs_err <= game_state.hit_window[1]:
            tick_color = (70, 170, 240)   # Blue
        else:
            tick_color = (255, 210, 90)   # Yellow

        # Draw the small vertical tick mark
        pygame.draw.line(screen, tick_color, (tick_x, bar_y + 1), (tick_x, bar_y + bar_height - 1), 2)

    # Optional: Calculate and display Unstable Rate (UR) text if there are enough hits
    if len(game_state.hit_errors) >= 5:
        errors = [err[0] for err in game_state.hit_errors]
        mean_err = sum(errors) / len(errors)
        variance = sum((e - mean_err) ** 2 for e in errors) / len(errors)
        std_dev = variance ** 0.5
        ur_value = std_dev * 10  # Standard osu! UR formula

        ur_text = renderer.small_font.render(f"UR: {ur_value:.1f}", True, GRAY)
        screen.blit(ur_text, (center_x - ur_text.get_width() // 2, bar_y - 22))

def draw_key_overlay(screen, renderer, game_state, held_inputs):
    """
    Draw an osu!-style key overlay showing currently held inputs.
    """

    keys = [
        ("M1", "mouse_left"),
        ("M2", "mouse_right"),
        ("K1", "z"),
        ("K2", "x"),
    ]

    box_size = 42
    spacing = 7
    margin = 18

    total_width = box_size * 4 + spacing * 3

    start_x = WIDTH - total_width - margin
    start_y = HEIGHT - box_size - margin

    for i, (label, input_name) in enumerate(keys):
        x = start_x + i * (box_size + spacing)
        y = start_y

        pressed = held_inputs.get(input_name, False)

        # Colors
        if pressed:
            background = (80, 190, 255)
            border = (180, 230, 255)
            text_color = (15, 20, 30)
        else:
            background = (25, 30, 40)
            border = (100, 110, 125)
            text_color = (170, 180, 195)

        # Key background
        pygame.draw.rect(
            screen,
            background,
            (x, y, box_size, box_size),
            border_radius=7
        )

        # Key border
        pygame.draw.rect(
            screen,
            border,
            (x, y, box_size, box_size),
            width=2,
            border_radius=7
        )

        # Key label
        text = renderer.font.render(label, True, text_color)

        screen.blit(
            text,
            (
                x + (box_size - text.get_width()) // 2,
                y + (box_size - text.get_height()) // 2
            )
        )

# Draw gameplay screen
def draw_gameplay(screen, renderer, game_state, current_time, cursor_position, held_inputs):
    screen.fill(BG)

    if current_time < 0:
        countdown = math.ceil(-current_time / 1000)
        countdown_text = renderer.title_font.render(str(countdown), True, YELLOW)
        screen.blit(
            countdown_text,
            (WIDTH // 2 - countdown_text.get_width() // 2,
             HEIGHT // 2)
        )

    pygame.draw.rect(screen, GRAY, (0, 0, WIDTH, HEIGHT), 3)

    visible_objects = [
        obj for obj in game_state.objects
        if not obj["hit"] and not obj["miss"]
    ]

    # Draw follow points underneath the hit objects.
    if game_state.settings["follow_points"]:
        for i in range(len(game_state.objects) - 1):
            obj_a = game_state.objects[i]
            obj_b = game_state.objects[i + 1]

            if not obj_b["hit"] and not obj_b["miss"]:
                draw_follow_points(
                    screen, obj_a, obj_b,
                    current_time, game_state.approach_time
                )

    # Draw slider tracks first.
    for obj in visible_objects:
        if obj["type"] == "slider":
            if current_time >= obj["time"] - game_state.approach_time:
                draw_slider_track(screen, obj, game_state, current_time)

    # Draw hit objects.
    visible_objects.sort(key=lambda obj: obj["time"], reverse=True)

    for obj in visible_objects:
        draw_circle(screen, renderer, obj, current_time, game_state)

        if obj["type"] == "slider":
            draw_slider_ball(screen, obj, current_time, game_state)

    # HUD
    hud = [
        f"Score: {game_state.score}",
        f"Combo: {game_state.combo}x",
        f"Accuracy: {game_state.accuracy:.2f}%",
        f"{game_state.misses} misses"
    ]

    for i, text in enumerate(hud):
        rendered = renderer.font.render(text, True, WHITE)
        screen.blit(rendered, (15, 10 + i * 28))

    map_text = renderer.small_font.render(
        game_state.current_map_name, True, GRAY
    )
    screen.blit(map_text, (WIDTH - map_text.get_width() - 15, 15))

    if game_state.paused:
        pause_text = renderer.title_font.render("PAUSED", True, YELLOW)
        screen.blit(
            pause_text,
            (WIDTH // 2 - pause_text.get_width() // 2,
             HEIGHT // 2)
        )

    draw_ur_bar(screen, renderer, game_state, pygame.time.get_ticks())
    draw_key_overlay(screen, renderer, game_state, held_inputs)
    
    if game_state.settings["human_input"] == True:
        draw_cursor(screen)
    else:
        draw_cursor(screen, (cursor_position[0], cursor_position[1]))