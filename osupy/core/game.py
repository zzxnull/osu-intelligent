import json
import math
import sys
import random
from pathlib import Path

import pygame
from audio.audio_manager import AudioManager

from config.settings import WIDTH, HEIGHT, FPS, SCALE, BEATMAP_FOLDER
from core.game_state import GameState
from core.beatmap import load_beatmap, get_difficulty, get_beatmap_length, get_beatmap_od
from core.difficulty import calculate_pp
from core.timing import slider_position
from graphics.renderer import Renderer
from screens.menu import draw_menu, MAX_VISIBLE_MAPS
from screens.settings import draw_settings, SETTINGS_OPTIONS
from screens.gameplay import draw_gameplay
from screens.results import draw_results
from screens.autoplay import draw_autoplay_menu, handle_autoplay_event, AUTOPLAY_DEFAULTS

PLAYLIST_DIR = Path("config/playlists")
SETTINGS_DIR = Path("config/settings_presets")


def load_json_config(directory, name):
    """Load config/<directory>/<name>.json."""
    path = Path(directory) / f"{name}.json"
    if not path.is_file():
        raise FileNotFoundError(f"Configuration file not found: {path}")

    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


class Game:
    def __init__(
        self,
        playlist_name=None,
        settings_name=None,
        autoplay=False,
        autoplay_config=None,
        enable_audio=True,
        enable_display=True
    ):
        pygame.display.init()
        pygame.font.init()
        self.screen = None

        if enable_display:
            self.enable_display()

        self.clock = pygame.time.Clock()

        self.audio = AudioManager(enabled=enable_audio)
        if enable_audio:
            self.audio.load_sounds()

        self.renderer = Renderer()
        self.game_state = GameState()
        self.running = True
        self.events = []

        # Logical input state. Coordinates are in beatmap/game coordinates,
        # not scaled display coordinates.
        self.input_x = WIDTH / (2 * SCALE)
        self.input_y = HEIGHT / (2 * SCALE)
        self.input_held = False

        self.held_inputs = {
            "mouse_left": False,
            "mouse_right": False,
            "z": False,
            "x": False,
        }

        # Playlist state. None means normal menu/free-select mode.
        self.playlist_name = None
        self.playlist_entries = []
        self.playlist_index = -1
        self.playlist_active = False

        # Autoplay state
        self.autoplay_entries = []
        self.autoplay_index = -1
        self.autoplay_active = False
        self.autoplay_selected = 0

        self.autoplay_editing = False
        self.autoplay_input_text = ""

        self.autoplay_requested = autoplay
        if autoplay_config:
            self.game_state.autoplay_config.update(autoplay_config)

        # The input backend is deliberately a setting so an AI/controller can
        # call aim() and click() without generating OS or pygame input events.

        if settings_name:
            self.load_visual_settings(settings_name)

        if playlist_name:
            self.load_playlist(playlist_name)
            if self.playlist_entries:
                self.start_playlist_map(0)
            else:
                print(f"Playlist '{playlist_name}' contains no maps.")

    # ------------------------------------------------------------------
    # Configuration
    # ------------------------------------------------------------------

    def load_visual_settings(self, name):
        data = load_json_config(SETTINGS_DIR, name)
        settings = data.get("settings", {})
        if not isinstance(settings, dict):
            raise ValueError(f"Settings in '{name}' must be a JSON object.")

        # Settings files contain global presentation/game UI settings.
        # Per-map modifiers remain controlled by the playlist entries.
        self.game_state.settings.update(settings)

    def resolve_map_path(self, filename):
        path = Path(filename)
        if path.is_absolute():
            return path

        # Prefer a path relative to the project root if it exists; otherwise
        # interpret the entry relative to BEATMAP_FOLDER.
        if path.is_file():
            return path

        return Path(BEATMAP_FOLDER) / path

    def load_playlist(self, name):
        data = load_json_config(PLAYLIST_DIR, name)
        entries = data.get("maps", [])

        if not isinstance(entries, list):
            raise ValueError(f"'maps' in playlist '{name}' must be a list.")

        validated = []
        for index, entry in enumerate(entries):
            if not isinstance(entry, dict) or not entry.get("file"):
                raise ValueError(
                    f"Playlist '{name}', map entry {index + 1} needs a 'file'."
                )

            validated.append({
                "file": self.resolve_map_path(entry["file"]),
                "speed_modifier": float(entry.get(
                    "speed_modifier",
                    self.game_state.settings.get("speed_modifier", 1.0)
                )),
                "difficulty_modifier": float(entry.get(
                    "difficulty_modifier",
                    self.game_state.settings.get("difficulty_modifier", 0)
                )),
                "hidden_modifier": int(entry.get(
                    "hidden_modifier",
                    self.game_state.settings.get("hidden_modifier", 0)
                )),
            })

        self.playlist_name = data.get("name", name)
        self.playlist_entries = validated
        self.playlist_index = -1
        self.playlist_active = True

        # Playlist mode starts directly in gameplay and never exposes the
        # free-select menu between playlist maps.
        self.game_state.beatmaps = []

    # ------------------------------------------------------------------
    # Autoplay configuration / progression
    # ------------------------------------------------------------------

    def open_autoplay_menu(self):
        self.game_state.state = "autoplay_menu"
        self.autoplay_selected = 0
        self.autoplay_editing = False
        self.autoplay_input_text = ""

    def get_autoplay_maps(self):
        config = self.game_state.autoplay_config

        eligible = []

        for entry in self.game_state.beatmaps:
            if not config["min_length"] <= entry["length"] <= config["max_length"]:
                continue

            if not config["min_od"] <= entry["od"] <= config["max_od"]:
                continue

            eligible.append(entry)

        return eligible

    def start_autoplay(self):
        config = self.game_state.autoplay_config

        available_mods = [
            mod for mod in ("ez", "nm", "hr")
            if config[f"allow_{mod}"]
        ]

        if not available_mods:
            print("No difficulty mods enabled!")
            return

        if not self.autoplay_active:
            self.autoplay_original_speed = self.game_state.settings["speed_modifier"]
            self.autoplay_original_difficulty = self.game_state.settings["difficulty_modifier"]
            self.autoplay_original_hidden = self.game_state.settings["hidden_modifier"]

        maps = self.get_autoplay_maps()

        if not maps:
            print("No maps match autoplay restrictions.")
            return

        if config["random_order"]:
            random.shuffle(maps)

        self.autoplay_entries = maps
        self.autoplay_index = 0
        self.autoplay_active = True

        self.start_autoplay_map(0)

    def start_autoplay_map(self, index):
        if index >= len(self.autoplay_entries):
            if self.game_state.autoplay_config["loop"]:
                self.start_autoplay()
            else:
                self._finish_autoplay()
            return

        entry = self.autoplay_entries[index]
        filename = entry["file"]

        config = self.game_state.autoplay_config

        # Random speed
        speed = random.uniform(
            config["min_speed"],
            config["max_speed"]
        )

        # Select difficulty mod
        available_mods = [
            mod for mod in ("ez", "nm", "hr")
            if config[f"allow_{mod}"]
        ]

        selected_mod = random.choice(available_mods)

        difficulty_modifiers = {
            "ez": -1,
            "nm": 0,
            "hr": 1
        }

        difficulty_modifier = difficulty_modifiers[selected_mod]

        # Randomize HD
        hidden_modifier = (
            1 if config["allow_hd"] and random.choice([True, False])
            else 0
        )

        # Apply selected settings
        self.game_state.settings["speed_modifier"] = speed
        self.game_state.settings["difficulty_modifier"] = difficulty_modifier
        self.game_state.settings["hidden_modifier"] = hidden_modifier

        self.autoplay_current_mods = [selected_mod.upper()]

        if hidden_modifier:
            self.autoplay_current_mods.append("HD")

        try:
            difficulty = get_difficulty(
                filename,
                speed,
                difficulty_modifier,
                hidden_modifier
            )

            # Check the FINAL randomized difficulty
            if not config["min_difficulty"] <= difficulty <= config["max_difficulty"]:
                print(
                    f"[Autoplay] Skipping {filename.stem} | "
                    f"{difficulty:.2f}* outside "
                    f"{config['min_difficulty']:.2f}–"
                    f"{config['max_difficulty']:.2f}*"
                )
                self.start_autoplay_map(index + 1)
                return

            self.game_state.current_map_difficulty = difficulty

            map_data = load_beatmap(filename, self.game_state)

            self.audio.load_music(
                self.game_state.current_map_audio,
                speed
            )

        except (ValueError, OSError) as error:
            print(f"Error loading autoplay map '{filename}': {error}")
            self.start_autoplay_map(index + 1)
            return

        self.autoplay_index = index

        print(
            f"[Autoplay] {filename.stem} | "
            f"{' + '.join(self.autoplay_current_mods)} | "
            f"{speed:.2f}x | "
            f"{difficulty:.2f}*"
        )

        self.reset_game(map_data, filename.stem)
        self._begin_song()

    def apply_map_modifiers(self, entry):
        settings = self.game_state.settings

        settings["speed_modifier"] = entry.get(
            "speed_modifier",
            settings["speed_modifier"]
        )
        settings["difficulty_modifier"] = entry.get(
            "difficulty_modifier",
            settings["difficulty_modifier"]
        )
        settings["hidden_modifier"] = entry.get(
            "hidden_modifier",
            settings["hidden_modifier"]
        )

    # ------------------------------------------------------------------
    # Main loop
    # ------------------------------------------------------------------

    def run(self):
        if self.autoplay_requested:
            self.load_beatmaps()
            self.start_autoplay()

        while self.running:
            self.clock.tick(FPS)
            self.handle_events()

            current_time = self.get_current_time()
            self.update(current_time)
            self.render(current_time)

        pygame.quit()
        sys.exit()

    def get_current_time(self):
        if self.game_state.state != "playing":
            return 0

        if self.game_state.paused:
            return self.game_state.pause_time

        return pygame.time.get_ticks() - self.game_state.start_time

    # ------------------------------------------------------------------
    # Beatmap list / free-select mode
    # ------------------------------------------------------------------

    def load_beatmaps(self):
        self.game_state.beatmaps = []

        for filename in Path(BEATMAP_FOLDER).glob("*.txt"):
            difficulty = get_difficulty(
                filename,
                self.game_state.settings["speed_modifier"],
                self.game_state.settings["difficulty_modifier"],
                self.game_state.settings["hidden_modifier"]
            )

            length = get_beatmap_length(filename)
            od = get_beatmap_od(filename)

            self.game_state.beatmaps.append({
                "file": filename,
                "name": filename.stem,
                "difficulty": difficulty,
                "length": length,
                "od": od
            })

        self.game_state.beatmaps.sort(key=lambda item: item["difficulty"])

    def update_beatmap_difficulties(self):
        settings = self.game_state.settings
        speed = settings["speed_modifier"]
        difficulty_modifier = settings["difficulty_modifier"]
        hidden = settings["hidden_modifier"]

        if (
            speed == self.game_state.last_calculated_speed_modifier
            and difficulty_modifier == self.game_state.last_calculated_difficulty_modifier
            and hidden == self.game_state.last_calculated_hidden_modifier
        ):
            return

        for beatmap in self.game_state.beatmaps:
            beatmap["difficulty"] = get_difficulty(
                beatmap["file"], speed, difficulty_modifier, hidden
            )

        self.game_state.last_calculated_speed_modifier = speed
        self.game_state.last_calculated_difficulty_modifier = difficulty_modifier
        self.game_state.last_calculated_hidden_modifier = hidden
        self.game_state.beatmaps.sort(key=lambda item: item["difficulty"])

    # ------------------------------------------------------------------
    # Gameplay events
    # ------------------------------------------------------------------

    def emit_event(self, event_type, **data):
        """Record a gameplay event for external systems."""
        self.events.append({
            "type": event_type,
            **data
        })

    def get_events(self):
        """Return pending events and clear the queue."""
        events = self.events
        self.events = []
        return events

    # ------------------------------------------------------------------
    # Reusable gameplay input API
    # ------------------------------------------------------------------

    def aim(self, x, y):
        """
        Move the logical cursor.

        x and y are in unscaled beatmap coordinates. An AI can call:
            game.aim(target_x, target_y)
        """
        self.input_x = float(x)
        self.input_y = float(y)

    def click(self, pressed=True, current_time=None):
        """
        Set the logical click/hold state.

        A rising edge (False -> True) attempts a hit.
        Keep pressed=True while following a slider, then call click(False).

        current_time is song time in milliseconds. If omitted, the game's
        current song time is used.
        """
        pressed = bool(pressed)
        self.input_held = pressed

        if not pressed:
            return False

        if self.game_state.state != "playing" or self.game_state.paused:
            return False

        if current_time is None:
            current_time = self.get_current_time()

        return self._register_hit(
            self.input_x, self.input_y, float(current_time)
        )

    def set_ai_input(self, x, y, key_z, key_x, current_time=None):
        """
        Apply AI cursor and key input.

        Coordinates are in unscaled beatmap coordinates.
        key_z and key_x represent the current held state.
        """

        self.aim(x, y)

        key_z = bool(key_z)
        key_x = bool(key_x)

        # For AI play event
        if key_z != self.held_inputs["z"]:
            self.emit_event(
                "key_press" if key_z else "key_release",
                key="z",
                time=current_time
            )

        if key_x != self.held_inputs["x"]:
            self.emit_event(
                "key_press" if key_x else "key_release",
                key="x",
                time=current_time
            )

        # Detect whether either key was newly pressed.
        new_press = (
            (key_z and not self.held_inputs["z"])
            or
            (key_x and not self.held_inputs["x"])
        )

        # Update individual key states.
        self.held_inputs["z"] = key_z
        self.held_inputs["x"] = key_x

        # Either key can maintain slider tracking.
        self.input_held = key_z or key_x

        # Register at most one hit per simulation step.
        if new_press:
            return self.click(True, current_time)

        return False

    def _register_hit(self, x, y, current_time):
        """Shared hit judgement used by both human and external inputs."""
        state = self.game_state

        for object_index, obj in enumerate(state.objects):
            if obj["hit"] or obj["miss"]:
                continue

            # A slider head can only be started once.
            if obj["type"] == "slider" and obj.get("started", False):
                continue

            timing_error = abs(current_time - obj["time"])
            distance = math.hypot(x - obj["x"], y - obj["y"])

            if (
                timing_error > state.hit_window[2]
                or distance > state.circle_radius
            ):
                continue

            if obj["type"] == "slider":
                obj["started"] = True
                obj["tracking"] = True
                self.audio.play_circle()

                # For AI play event
                obj["tracking_samples"] = 0
                obj["tracking_successes"] = 0
            else:
                obj["hit"] = True
                self.audio.play_circle()

            great_window, ok_window, _meh_window = state.hit_window
            signed_error = current_time - obj["time"]
            state.hit_errors.append((signed_error, pygame.time.get_ticks()))

            if timing_error <= great_window:
                base_points = 300
                state.count_300 += 1
            elif timing_error <= ok_window:
                base_points = 100
                state.count_100 += 1
            else:
                base_points = 50
                state.count_50 += 1

            combo_multiplier = 1.0 + state.combo
            state.score += int(base_points * combo_multiplier)
            state.combo += 1
            state.max_combo = max(state.max_combo, state.combo)

            # Create data event
            self.emit_event(
                "slider_start" if obj["type"] == "slider" else "circle_hit",
                object_index=object_index,
                result=base_points,
                timing_error=signed_error,
                time=current_time
            )
            
            return True

        return False

    def _poll_human_gameplay_input(self):
        """Read pygame controls only when human_input is 'human'."""

        mouse_x, mouse_y = pygame.mouse.get_pos()
        self.aim(mouse_x / SCALE, mouse_y / SCALE)

        mouse_buttons = pygame.mouse.get_pressed()
        keys = pygame.key.get_pressed()

        current_inputs = {
            "mouse_left": mouse_buttons[0],
            "mouse_right": mouse_buttons[2],
            "z": keys[pygame.K_z],
            "x": keys[pygame.K_x],
        }

        # Check each input independently for a new press.
        for input_name, pressed in current_inputs.items():
            previously_pressed = self.held_inputs[input_name]

            if pressed and not previously_pressed:
                self.click(True)

            self.held_inputs[input_name] = pressed

        # Update the overall hold state for sliders.
        self.input_held = any(current_inputs.values())

    # ------------------------------------------------------------------
    # Events
    # ------------------------------------------------------------------

    def handle_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
                continue

            # Autoplay menu handles ALL its own events (keyboard + mouse wheel).
            if self.game_state.state == "autoplay_menu":
                action, selected, editing, input_text = handle_autoplay_event(
                    event,
                    self.game_state.autoplay_config,
                    self.autoplay_selected,
                    self.autoplay_editing,
                    self.autoplay_input_text
                )

                self.autoplay_selected = selected
                self.autoplay_editing = editing
                self.autoplay_input_text = input_text

                if action == "start":
                    self.start_autoplay()
                elif action == "back":
                    self.return_to_menu()
                elif action == "invalid":
                    print("Invalid autoplay settings!")

                continue

            if event.type == pygame.KEYDOWN:
                if self.game_state.state == "menu":
                    if event.key == pygame.K_ESCAPE:
                        self.running = False
                    elif event.key == pygame.K_UP and self.game_state.beatmaps:
                        self.game_state.selected_map = (
                            self.game_state.selected_map - 1
                        ) % len(self.game_state.beatmaps)
                    elif event.key == pygame.K_DOWN and self.game_state.beatmaps:
                        self.game_state.selected_map = (
                            self.game_state.selected_map + 1
                        ) % len(self.game_state.beatmaps)
                    elif event.key == pygame.K_RETURN:
                        self.start_game()
                    elif event.key == pygame.K_TAB:
                        self.open_settings()
                    elif event.key == pygame.K_a:
                        self.open_autoplay_menu()

                    if self.game_state.beatmaps:
                        if self.game_state.selected_map < self.game_state.scroll_offset:
                            self.game_state.scroll_offset = self.game_state.selected_map
                        elif self.game_state.selected_map >= (
                            self.game_state.scroll_offset + MAX_VISIBLE_MAPS
                        ):
                            self.game_state.scroll_offset = (
                                self.game_state.selected_map - MAX_VISIBLE_MAPS + 1
                            )

                elif self.game_state.state == "settings":
                    if event.key in (pygame.K_ESCAPE, pygame.K_TAB):
                        self.return_to_menu()

                    elif event.key == pygame.K_UP:
                        self.game_state.selected_setting = (
                            self.game_state.selected_setting - 1
                        ) % len(SETTINGS_OPTIONS)

                    elif event.key == pygame.K_DOWN:
                        self.game_state.selected_setting = (
                            self.game_state.selected_setting + 1
                        ) % len(SETTINGS_OPTIONS)

                    elif event.key in (pygame.K_LEFT, pygame.K_RIGHT):
                        _, key, minimum, maximum, step = (
                            SETTINGS_OPTIONS[self.game_state.selected_setting]
                        )

                        current = self.game_state.settings[key]

                        if isinstance(current, bool):
                            self.game_state.settings[key] = not current

                        elif event.key == pygame.K_LEFT:
                            self.game_state.settings[key] = max(
                                minimum, current - step
                            )

                        else:
                            self.game_state.settings[key] = min(
                                maximum, current + step
                            )

                elif self.game_state.state == "autoplay_menu":
                    action, selected, editing, input_text = handle_autoplay_event(
                        event,
                        self.game_state.autoplay_config,
                        self.autoplay_selected,
                        self.autoplay_editing,
                        self.autoplay_input_text
                    )
                    self.autoplay_selected = selected
                    self.autoplay_editing = editing
                    self.autoplay_input_text = input_text
                    if action == "start":
                        self.start_autoplay()
                    elif action == "back":
                        self.return_to_menu()
                    elif action == "invalid":
                        print("Invalid autoplay settings!")

                elif self.game_state.state == "playing":
                    if event.key == pygame.K_ESCAPE:
                        if self.playlist_active or self.autoplay_active:
                            self._finish_map()
                        else:
                            self.return_to_menu()

                    elif event.key == pygame.K_r:
                        if self.autoplay_active:
                            self.start_autoplay_map(self.autoplay_index)

                        elif self.playlist_active:
                            self.start_playlist_map(self.playlist_index)

                        else:
                            self.start_game()

                elif self.game_state.state == "results":
                    if event.key == pygame.K_ESCAPE:
                        self.leave_results()

            if event.type == pygame.MOUSEBUTTONDOWN:
                if self.game_state.state == "menu":
                    if event.button == pygame.BUTTON_WHEELUP and self.game_state.beatmaps:
                        self.game_state.selected_map = (
                            self.game_state.selected_map - 1
                        ) % len(self.game_state.beatmaps)
                    elif event.button == pygame.BUTTON_WHEELDOWN and self.game_state.beatmaps:
                        self.game_state.selected_map = (
                            self.game_state.selected_map + 1
                        ) % len(self.game_state.beatmaps)

                    if self.game_state.beatmaps:
                        if self.game_state.selected_map < self.game_state.scroll_offset:
                            self.game_state.scroll_offset = self.game_state.selected_map
                        elif self.game_state.selected_map >= (
                            self.game_state.scroll_offset + MAX_VISIBLE_MAPS
                        ):
                            self.game_state.scroll_offset = (
                                self.game_state.selected_map - MAX_VISIBLE_MAPS + 1
                            )

                elif self.game_state.state == "settings":
                    if event.button == pygame.BUTTON_WHEELUP:
                        self.game_state.selected_setting = (
                            self.game_state.selected_setting - 1
                        ) % len(SETTINGS_OPTIONS)
                    elif event.button == pygame.BUTTON_WHEELDOWN:
                        self.game_state.selected_setting = (
                            self.game_state.selected_setting + 1
                        ) % len(SETTINGS_OPTIONS)

                elif self.game_state.state == "results":
                    if event.button == pygame.BUTTON_LEFT:
                        self.leave_results()

    # ------------------------------------------------------------------
    # Starting maps / playlist progression
    # ------------------------------------------------------------------

    def start_game(self):
        """Start the selected free-select map."""
        if not self.game_state.beatmaps:
            return

        selected_entry = self.game_state.beatmaps[
            self.game_state.selected_map
        ]
        selected = Path(selected_entry["file"])

        try:
            self.game_state.current_map_difficulty = selected_entry["difficulty"]
            map_data = load_beatmap(selected, self.game_state)
            self.audio.load_music(self.game_state.current_map_audio, self.game_state.settings["speed_modifier"])
        except (ValueError, OSError) as error:
            print(f"Error loading map: {error}")
            return

        self.reset_game(map_data, selected.stem)
        self._begin_song()

    def is_map_finished(self, current_time):
        objects = self.game_state.objects

        # Find the end time of the final object.
        last_object_end = max(
            (
                obj["end_time"]
                if obj["type"] == "slider"
                else obj["time"]
            )
            for obj in objects
        ) if objects else 0

        # Every object must have been hit or missed.
        all_objects_resolved = all(
            obj["hit"] or obj["miss"]
            for obj in objects
        )

        return (
            all_objects_resolved
            and current_time >= last_object_end + 500
        )

    def start_playlist_map(self, index):
        """Load a playlist entry directly, without showing the menu."""
        if index < 0 or index >= len(self.playlist_entries):
            # self._finish_playlist()
            self.start_playlist_map(0)
            return

        entry = self.playlist_entries[index]
        filename = entry["file"]

        self.apply_map_modifiers(entry)

        try:
            difficulty = get_difficulty(
                filename,
                self.game_state.settings["speed_modifier"],
                self.game_state.settings["difficulty_modifier"],
                self.game_state.settings["hidden_modifier"]
            )
            self.game_state.current_map_difficulty = difficulty
            map_data = load_beatmap(filename, self.game_state)
            self.audio.load_music(self.game_state.current_map_audio, self.game_state.settings["speed_modifier"])
        except (ValueError, OSError) as error:
            print(f"Error loading playlist map '{filename}': {error}")
            # Skip an unreadable entry and continue with the next one.
            self.playlist_index = index
            self.start_playlist_map(index + 1)
            return

        self.playlist_index = index
        self.reset_game(map_data, filename.stem)
        self._begin_song()

    def _begin_song(self):
        self.input_held = False
        self.game_state.start_time = (
            pygame.time.get_ticks()
            + self.game_state.settings["pre_song_delay"]
        )
        self.game_state.music_started = False
        self.game_state.state = "playing"
        self.game_state.paused = False

    def reset_game(self, map_data, map_name):
        """Reset the GameState for a newly loaded map."""
        state = self.game_state

        state.objects = map_data["objects"]
        state.circle_radius = map_data["circle_radius"]
        state.approach_time = map_data["approach_time"]
        state.hit_window = map_data["hit_window"]
        state.current_map_name = map_name

        self.events.clear()

        self.input_x = WIDTH / (2 * SCALE)
        self.input_y = HEIGHT / (2 * SCALE)
        self.input_held = False

        self.held_inputs = {
            "mouse_left": False,
            "mouse_right": False,
            "z": False,
            "x": False,
        }

        state.score = 0
        state.combo = 0
        state.max_combo = 0
        state.misses = 0
        state.count_300 = 0
        state.count_100 = 0
        state.count_50 = 0
        state.hit_errors.clear()

        state.paused = False
        state.pause_time = 0

    def _finish_map(self):
        try:
            """Calculate the current result and show it."""
            if self.game_state.state != "playing":
                return

            self.game_state.performance_points = calculate_pp(
                self.game_state,
                self.game_state.current_map_difficulty,
                self.game_state.accuracy,
                len(self.game_state.objects),
                self.game_state.current_map_OD,
                False
            )
            self.audio.stop_music()
            self.game_state.paused = False
            self.game_state.state = "results"
            self.input_held = False
        except:
            print("lol _finish_map died")

    def leave_results(self):
        """
        Leaving results advances autoplay or playlist.
        """
        if self.autoplay_active:
            self.start_autoplay_map(self.autoplay_index + 1)

        elif self.playlist_active:
            self.start_playlist_map(self.playlist_index + 1)

        else:
            self.return_to_menu()

    def _finish_playlist(self):
        self.playlist_active = False
        self.playlist_entries = []
        self.playlist_index = -1
        self.game_state.paused = False
        # Do not return to the menu after a playlist. End the application.
        self.running = False

    def _finish_autoplay(self):
        self.autoplay_active = False
        self.autoplay_entries = []
        self.autoplay_index = -1

        settings = self.game_state.settings

        settings["speed_modifier"] = self.autoplay_original_speed
        settings["difficulty_modifier"] = self.autoplay_original_difficulty
        settings["hidden_modifier"] = self.autoplay_original_hidden

        self.update_beatmap_difficulties()
        self.return_to_menu()

    def return_to_menu(self):
        self.audio.stop_music()
        self.game_state.paused = False
        self.game_state.state = "menu"
        self.input_held = False
        self.update_beatmap_difficulties()

    def open_settings(self):
        self.game_state.paused = False
        self.game_state.state = "settings"

    # ------------------------------------------------------------------
    # Per-frame update
    # ------------------------------------------------------------------

    # Simulation_only -> for AI inputs
    def update(self, current_time, simulation_only=False):
        if self.game_state.state == "menu":
            if not self.game_state.beatmaps:
                self.load_beatmaps()

        elif self.game_state.state == "playing":
            if not simulation_only:
                # Start music
                if not self.game_state.music_started:
                    if pygame.time.get_ticks() >= self.game_state.start_time:
                        if self.audio.music_loaded:
                            self.audio.play_music()
                            self.game_state.music_started = True
                        else:
                            print("[Game] Music was not loaded!")

            # Gameplay loop
            if not self.game_state.paused:
                if not simulation_only and self.game_state.settings["human_input"]:
                    self._poll_human_gameplay_input()
                    
                self.update_sliders(current_time)

                if not simulation_only:
                    # Send data (slider) to audio manager for slide sound
                    self.audio.update_slider_audio(self.game_state)

                for object_index, obj in enumerate(self.game_state.objects):
                    if obj["hit"] or obj["miss"]:
                        continue

                    deadline = (
                        obj["end_time"] if obj["type"] == "slider"
                        else obj["time"]
                    )

                    if current_time > deadline + self.game_state.hit_window[2]:
                        obj["miss"] = True
                        self.game_state.combo = 0
                        self.game_state.misses += 1
                        self.emit_event(
                            "object_miss",
                            object_index=object_index,
                            object_type=obj["type"],
                            time=current_time
                        )

                if self.game_state.objects:
                    last_object_end = max(
                        obj["end_time"] if obj["type"] == "slider" else obj["time"]
                        for obj in self.game_state.objects
                    )
                else:
                    last_object_end = 0

                if (
                    all(obj["hit"] or obj["miss"] for obj in self.game_state.objects)
                    and current_time >= last_object_end + 500
                ):
                    if self.is_map_finished(current_time):
                        if not simulation_only:
                            self._finish_map()

        if not simulation_only:
            pygame.mouse.set_visible(self.game_state.state != "playing")

    def update_sliders(self, current_time):
        state = self.game_state

        for obj in state.objects:
            if obj["type"] != "slider" or not obj.get("started", False):
                continue
            if obj["hit"] or obj["miss"]:
                continue

            ball_x, ball_y = slider_position(obj, current_time)
            distance = math.hypot(
                self.input_x - ball_x,
                self.input_y - ball_y
            )

            obj["tracking"] = (
                self.input_held
                and distance <= state.circle_radius * 2.0
            )

            obj["tracking_samples"] += 1
            if obj["tracking"]:
                obj["tracking_successes"] += 1

            if current_time >= obj["end_time"]:
                samples = obj["tracking_samples"]
                successes = obj["tracking_successes"]
                tracking_quality = (
                    successes / samples if samples > 0 else 0.0
                )

                if obj["tracking"]:
                    obj["hit"] = True

                    self.emit_event(
                        "slider_complete",
                        object_index=state.objects.index(obj),
                        tracking_quality=tracking_quality,
                        time=current_time
                    )
                else:
                    obj["miss"] = True
                    state.misses += 1
                    state.combo = 0

                    self.emit_event(
                        "slider_break",
                        object_index=state.objects.index(obj),
                        tracking_quality=tracking_quality,
                        time=current_time
                    )

    # ------------------------------------------------------------------
    # Rendering
    # ------------------------------------------------------------------

    def enable_display(self):
        if self.screen is not None:
            return

        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        pygame.display.set_caption("osu!py")

    def render(self, current_time):
        if self.screen is None:
            return

        if self.game_state.state == "menu":
            draw_menu(self.screen, self.renderer, self.game_state)

        elif self.game_state.state == "settings":
            draw_settings(self.screen, self.renderer, self.game_state)

        elif self.game_state.state == "autoplay_menu":
            draw_autoplay_menu(
                self.screen,
                self.renderer,
                self.game_state.autoplay_config,
                self.autoplay_selected,
                self.autoplay_editing,
                self.autoplay_input_text
            )

        elif self.game_state.state == "playing":
            draw_gameplay(
                self.screen,
                self.renderer,
                self.game_state,
                current_time,
                (self.input_x, self.input_y),
                self.held_inputs
            )

        elif self.game_state.state == "results":
            draw_results(self.screen, self.renderer, self.game_state)

        pygame.display.flip()