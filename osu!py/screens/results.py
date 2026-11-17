from config.settings import WIDTH, BG, WHITE, YELLOW, CYAN, GRAY

def draw_results(screen, renderer, game_state):
    screen.fill(BG)

    title = renderer.title_font.render("MAP COMPLETE!", True, YELLOW)
    screen.blit(title, (WIDTH // 2 - title.get_width() // 2, 80))

    # Score and summary
    results = [
        f"Map: {game_state.current_map_name}",
        f"", # Line skip
        f"Score: {game_state.score}",
        f"Max Combo: {game_state.max_combo}x",
        f"Performance: {game_state.performance_points:.2f}",
        f"Accuracy: {game_state.accuracy:.2f}%",
        f"", # Line skip
        f"Great - Ok - Meh - Miss:",
        f"{game_state.count_300} - {game_state.count_100} - {game_state.count_50} - {game_state.misses}",
    ]

    for i, text in enumerate(results):
        # Color code specific rows for extra visual flair
        color = WHITE
        if "Accuracy" in text:
            color = CYAN
        elif "Performance" in text:
            color = YELLOW

        rendered = renderer.font.render(text, True, color)
        screen.blit(
            rendered,
            (
                WIDTH // 2 - rendered.get_width() // 2,
                150 + i * 32
            )
        )

    controls = [
        "LEFT CLICK / ESC : Quit"
    ]

    for i, instruction in enumerate(controls):
        text = renderer.small_font.render(instruction, True, GRAY)
        screen.blit(text, (WIDTH // 2 - text.get_width() // 2, 495 + i * 22))