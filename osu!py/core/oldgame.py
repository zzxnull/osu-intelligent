import math
import sys
import pygame
from config.settings import WIDTH, HEIGHT, FPS, SCALE, BEATMAP_FOLDER
from core.game_state import GameState
from core.beatmap import load_beatmap, get_difficulty
from core.difficulty import calculate_pp
from core.timing import slider_position
from graphics.renderer import Renderer
from screens.menu import draw_menu, MAX_VISIBLE_MAPS
from screens.settings import draw_settings, SETTINGS_OPTIONS
from screens.gameplay import draw_gameplay
from screens.results import draw_results

class Game:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        pygame.display.set_caption("Python osu! Prototype")
        self.clock = pygame.time.Clock()
        
        self.renderer = Renderer()
        self.game_state = GameState()
        self.running = True

    def run(self):
        while self.running:
            self.clock.tick(FPS)

            # 1. Handle inputs first (so resets like K_r happen immediately)
            self.handle_events()

            # 2. Calculate current_time AFTER inputs are processed
            current_time = 0
            if self.game_state.state == "playing":
                if self.game_state.paused:
                    current_time = self.game_state.pause_time
                else:
                    current_time = pygame.time.get_ticks() - self.game_state.start_time

            # 3. Update and render using the fresh, accurate time
            self.update(current_time)
            self.render(current_time)

        pygame.quit()
        sys.exit()

    def load_beatmaps(self):
        self.game_state.beatmaps = []

        for filename in BEATMAP_FOLDER.glob("*.txt"):
            difficulty = get_difficulty(
                filename,
                self.game_state.settings["speed_modifier"],
                self.game_state.settings["difficulty_modifier"],
                self.game_state.settings["hidden_modifier"]
            )

            self.game_state.beatmaps.append({
                "file": filename,
                "name": filename.stem,
                "difficulty": difficulty
            })
        # Sort maps by difficulty, for the time being
        self.game_state.beatmaps = sorted(self.game_state.beatmaps, key=lambda x: x['difficulty'])

    def update_beatmap_difficulties(self):
        current_speed_modifier = self.game_state.settings["speed_modifier"]
        current_difficulty_modifier = self.game_state.settings["difficulty_modifier"]
        current_hidden_modifier = self.game_state.settings["hidden_modifier"]

        # If there is no change, do nothing
        if (current_speed_modifier == self.game_state.last_calculated_speed_modifier and
            current_difficulty_modifier == self.game_state.last_calculated_difficulty_modifier and
            current_hidden_modifier == self.game_state.last_calculated_hidden_modifier):
            return

        for beatmap in self.game_state.beatmaps:
            beatmap["difficulty"] = get_difficulty(
                beatmap["file"],
                current_speed_modifier,
                current_difficulty_modifier,
                current_hidden_modifier
            )
        self.game_state.last_calculated_speed_modifier = current_speed_modifier
        self.game_state.last_calculated_difficulty_modifier = current_difficulty_modifier
        self.game_state.last_calculated_hidden_modifier = current_hidden_modifier
        # Sort maps by difficulty
        self.game_state.beatmaps = sorted(self.game_state.beatmaps, key=lambda x: x['difficulty'])

    def handle_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False

            # Key down events
            if event.type == pygame.KEYDOWN:
                if self.game_state.state == "menu":
                    if event.key == pygame.K_ESCAPE:
                        self.running = False
                    elif event.key == pygame.K_UP:
                        if self.game_state.beatmaps:
                            self.game_state.selected_map = (self.game_state.selected_map - 1) % len(self.game_state.beatmaps)
                    elif event.key == pygame.K_DOWN:
                        if self.game_state.beatmaps:
                            self.game_state.selected_map = (self.game_state.selected_map + 1) % len(self.game_state.beatmaps)
                    elif event.key == pygame.K_RETURN:
                        self.start_game()
                    elif event.key == pygame.K_TAB:
                        self.open_settings()

                    if self.game_state.beatmaps:
                        if self.game_state.selected_map < self.game_state.scroll_offset:
                            self.game_state.scroll_offset = self.game_state.selected_map
                        elif self.game_state.selected_map >= self.game_state.scroll_offset + MAX_VISIBLE_MAPS:
                            self.game_state.scroll_offset = self.game_state.selected_map - MAX_VISIBLE_MAPS + 1

                elif self.game_state.state == "settings":
                    if event.key == pygame.K_UP:
                        self.game_state.selected_setting = (self.game_state.selected_setting - 1) % len(SETTINGS_OPTIONS)
                    elif event.key == pygame.K_DOWN:
                        self.game_state.selected_setting = (self.game_state.selected_setting + 1) % len(SETTINGS_OPTIONS)
                    elif event.key == pygame.K_ESCAPE:
                        self.update_beatmap_difficulties()
                        self.return_to_menu()
                    # Ajust settings
                    elif event.key in (pygame.K_LEFT, pygame.K_RIGHT):
                        name, key, minimum, maximum, step = (SETTINGS_OPTIONS[self.game_state.selected_setting])

                        current = self.game_state.settings[key]
                        if isinstance(current, bool):
                            self.game_state.settings[key] = not current
                        else:
                            if event.key == pygame.K_LEFT:
                                self.game_state.settings[key] = max(minimum, current - step)
                            elif event.key == pygame.K_RIGHT:
                                self.game_state.settings[key] = min(maximum, current + step)
                
                elif self.game_state.state == "playing":
                    if event.key == pygame.K_ESCAPE:
                        self.return_to_menu()
                    elif event.key == pygame.K_p:
                        if self.game_state.paused:
                            self.game_state.start_time = pygame.time.get_ticks() - self.game_state.pause_time
                            self.game_state.paused = False
                        else:
                            # We need current time calculation helper or access current_time
                            self.game_state.pause_time = pygame.time.get_ticks() - self.game_state.start_time
                            self.game_state.paused = True
                    elif event.key == pygame.K_r:
                        self.start_game()

                elif self.game_state.state == "results":
                    if event.key == pygame.K_ESCAPE:
                        self.return_to_menu()

            # Mouse events
            if event.type == pygame.MOUSEBUTTONDOWN:
                if self.game_state.state == "menu":
                    if event.button == pygame.BUTTON_WHEELUP:
                        if self.game_state.beatmaps:
                            self.game_state.selected_map = (self.game_state.selected_map - 1) % len(self.game_state.beatmaps)
                    elif event.button == pygame.BUTTON_WHEELDOWN:
                        if self.game_state.beatmaps:
                            self.game_state.selected_map = (self.game_state.selected_map + 1) % len(self.game_state.beatmaps)

                elif self.game_state.state == "settings":
                    if event.button == pygame.BUTTON_WHEELUP:
                        self.game_state.selected_setting = (self.game_state.selected_setting - 1) % len(SETTINGS_OPTIONS)
                    elif event.button == pygame.BUTTON_WHEELDOWN:
                        self.game_state.selected_setting = (self.game_state.selected_setting + 1) % len(SETTINGS_OPTIONS)

                elif self.game_state.state == "results":
                    if event.button == pygame.BUTTON_LEFT:
                        self.return_to_menu()

            # Hitting the circle
            if self.game_state.state == "playing" and not self.game_state.paused:
                if (
                    (event.type == pygame.MOUSEBUTTONDOWN and event.button == pygame.BUTTON_LEFT) or
                    (event.type == pygame.MOUSEBUTTONDOWN and event.button == pygame.BUTTON_RIGHT) or
                    (event.type == pygame.KEYDOWN and event.key == pygame.K_z) or
                    (event.type == pygame.KEYDOWN and event.key == pygame.K_x)
                ):
                    mx, my = pygame.mouse.get_pos()
                    mx /= SCALE
                    my /= SCALE

                    current_time = pygame.time.get_ticks() - self.game_state.start_time

                    for obj in self.game_state.objects or obj.get("started", False):
                        if obj["hit"] or obj["miss"]:
                            continue

                        timing_error = abs(current_time - obj["time"])
                        distance = math.hypot(mx - obj["x"], my - obj["y"])

                        # Must be within the outermost hit window (Meh) and circle radius
                        if timing_error <= self.game_state.hit_window[2] and distance <= self.game_state.circle_radius:
                            if obj["type"] == "slider":
                                obj["started"] = True
                                obj["tracking"] = True
                            else:
                                obj["hit"] = True

                            great_window, ok_window, meh_window = self.game_state.hit_window

                            # Calculate signed error (negative = early, positive = late)
                            signed_error = current_time - obj["time"]
                            self.game_state.hit_errors.append((signed_error, pygame.time.get_ticks()))

                            if timing_error <= great_window:
                                base_points = 300
                                self.game_state.count_300 += 1
                            elif timing_error <= ok_window:
                                base_points = 100
                                self.game_state.count_100 += 1
                            else:
                                base_points = 50
                                self.game_state.count_50 += 1

                            combo_multiplier = 1.0 + (self.game_state.combo * 1.0)
                            earned_score = int(base_points * combo_multiplier)

                            self.game_state.score += earned_score
                            self.game_state.combo += 1
                            
                            if self.game_state.combo > self.game_state.max_combo:
                                self.game_state.max_combo = self.game_state.combo
                            break

    def start_game(self):
        if not self.game_state.beatmaps:
            return

        selected = self.game_state.beatmaps[self.game_state.selected_map]['file']
        try:
            self.game_state.current_map_difficulty = self.game_state.beatmaps[self.game_state.selected_map]['difficulty']
            map_data = load_beatmap(selected, self.game_state)
        except (ValueError, OSError) as error:
            print(f"Error loading map: {error}")
            return

        # Pass map data and name to reset_game, which handles all variable clearing
        self.game_state.reset_game(map_data, selected.stem)
        self.game_state.start_time = pygame.time.get_ticks() + self.game_state.settings["pre_song_delay"]
        self.game_state.state = "playing"

    def reset_game(self, map_data, map_name):
        self.objects = map_data["objects"]
        self.circle_radius = map_data["circle_radius"]
        self.approach_time = map_data["approach_time"]
        self.hit_window = map_data["hit_window"]
        self.current_map_name = map_name
        
        # Reset all gameplay stats & score counters
        self.score = 0
        self.combo = 0
        self.max_combo = 0
        self.misses = 0
        self.count_300 = 0
        self.count_100 = 0
        self.count_50 = 0
        
        # Clear UR bar history ticks
        self.hit_errors.clear()
        
        self.paused = False
        self.pause_time = 0

    def return_to_menu(self):
        self.game_state.paused = False
        self.game_state.state = "menu"

    def open_settings(self):
        self.game_state.paused = False
        self.game_state.state = "settings"

    def update(self, current_time):
        if self.game_state.state == "menu":
            if self.game_state.beatmaps == []:
                self.load_beatmaps()

        elif self.game_state.state == "playing" and not self.game_state.paused:

            # Update active sliders first
            self.update_sliders(self.game_state, current_time)

            # Automatic miss detection
            for obj in self.game_state.objects:
                if obj["hit"] or obj["miss"]:
                    continue

                # Sliders get until their endpoint to complete.
                deadline = (
                    obj["end_time"] if obj["type"] == "slider"
                    else obj["time"]
                )

                if current_time > deadline + self.game_state.hit_window[2]:
                    obj["miss"] = True
                    self.game_state.combo = 0
                    self.game_state.misses += 1

            # Check whether the map is finished
            if (
                all(obj["hit"] or obj["miss"] for obj in self.game_state.objects)
                and current_time >= max(
                    (
                        obj["end_time"] if obj["type"] == "slider" else obj["time"]
                    )
                    for obj in self.game_state.objects
                ) + 500 # Delay time before result screen
            ):
                self.game_state.performance_points = calculate_pp(
                    self.game_state,
                    self.game_state.current_map_difficulty,
                    False
                )
                self.game_state.state = "results"

        pygame.mouse.set_visible(self.game_state.state != "playing")

    def update_sliders(self, game_state, current_time):
        mouse_x, mouse_y = pygame.mouse.get_pos()
        mouse_x /= SCALE
        mouse_y /= SCALE

        mouse_buttons = pygame.mouse.get_pressed()
        keys = pygame.key.get_pressed()

        holding = (
            mouse_buttons[0]
            or mouse_buttons[2]
            or keys[pygame.K_z]
            or keys[pygame.K_x]
        )

        for obj in game_state.objects:
            if obj["type"] != "slider" or not obj.get("started", False):
                continue

            if obj["hit"] or obj["miss"]:
                continue

            ball_x, ball_y = slider_position(obj, current_time)
            distance = math.hypot(mouse_x - ball_x, mouse_y - ball_y)

            obj["tracking"] = (
                holding
                and distance <= game_state.circle_radius * 2.0
            )

            if current_time >= obj["end_time"]:
                if obj["tracking"]:
                    obj["hit"] = True
                else:
                    obj["miss"] = True
                    game_state.misses += 1
                    game_state.combo = 0

    def render(self, current_time):
        if self.game_state.state == "menu":
            draw_menu(self.screen, self.renderer, self.game_state)
        if self.game_state.state == "settings":
            draw_settings(self.screen, self.renderer, self.game_state)
        elif self.game_state.state == "playing":
            draw_gameplay(self.screen, self.renderer, self.game_state, current_time)
        elif self.game_state.state == "results":
            draw_results(self.screen, self.renderer, self.game_state)

        pygame.display.flip()