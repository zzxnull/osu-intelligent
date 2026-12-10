# ai/environment/osupy_env.py
import numpy as np
import pygame
from environment.base_env import BaseGameEnv

# Import osupy/core/game_context
import sys
from pathlib import Path

# Find osu-intelligent/
ROOT_DIR = Path(__file__).resolve().parents[2]

# Add osupy/ to Python's import paths
OSUPY_DIR = ROOT_DIR / "osupy"
sys.path.insert(0, str(OSUPY_DIR))

# Import the actual game context function
from core.game_context import get_game_context

class OsuPyEnv(BaseGameEnv):
    """
    Gymnasium environment for training an AI to play OsuPy.

    Connects the generic AI framework to the OsuPy game.
    """

    def __init__(
        self,
        game,
        adapter,
        simulation_rate=60,
        max_episode_steps=100000,
        render_mode=None,
        render_interval=1,
        training_mode="standard"
    ):
        super().__init__(
            adapter=adapter,
            max_episode_steps=max_episode_steps,
        )

        if simulation_rate < 0:
            raise ValueError("simulation_rate must be positive")
        if max_episode_steps < 1:
            raise ValueError("max_episode_steps must be at least 1")
        if render_mode not in (None, "realtime", "fast"):
            raise ValueError(f"Unsupported render mode: {render_mode}")
        if render_interval < 1:
            raise ValueError("render_interval must be at least 1")
        if training_mode not in ("standard", "relax"):
            raise ValueError(f"Unsupported training mode: {training_mode}")

        self.game = game
        self.render_mode = render_mode
        self.render_interval = render_interval
        self.training_mode = training_mode
        self.relax_release_next_step = False

        if self.render_mode is not None:
            self.game.enable_display()

        # Fixed simulation timestep.
        # 120 updates per second = approximately 8.33 ms per step.
        self.simulation_rate = simulation_rate
        self.simulation_dt = 1000.0 / simulation_rate
        self.current_time = 0.0

        self.render_clock = pygame.time.Clock()
        self.step_count = 0

    # ============================================================
    # RESET
    # ============================================================

    def _reset_game(self, seed=None, options=None):
        self.current_time = 0.0
        self.step_count = 0
        self.relax_release_next_step = False

        options = options or {}

        map_data = options["map_data"]
        map_name = options.get("map_name", "Training Map")

        self.game.reset_game(map_data, map_name)

        self.game.game_state.settings["human_input"] = False

        # Start gameplay without the normal music/countdown system.
        self.game.game_state.state = "playing"
        self.game.game_state.music_started = True

        context = get_game_context(
            self.game.game_state,
            self.current_time,
            cursor_position=(0,0)
        )

        return context, {}

    # ============================================================
    # RELAX
    # ============================================================

    def _get_relax_input(self, x, y):
        state = self.game.game_state

        if self.relax_release_next_step:
            self.relax_release_next_step = False
            return False, False

        for obj in state.objects:
            if obj["hit"] or obj["miss"]:
                continue

            if obj["type"] == "slider":
                continue

            if abs(self.current_time - obj["time"]) <= self.simulation_dt / 2:
                self.relax_release_next_step = True
                return True, False

        return False, False

    # ============================================================
    # STEP
    # ============================================================

    def _step_game(self, action):
        if self.render_mode == "realtime":
            self.render_clock.tick(self.simulation_rate)

        # Convert [-1, 1] into playfield coordinates.
        x = (float(action[0]) + 1.0) * 0.5 * 512
        y = (float(action[1]) + 1.0) * 0.5 * 384

        # Convert continuous outputs into key states.
        if self.training_mode == "relax":
            key_z, key_x = self._get_relax_input(x, y)
        else:
            key_z = bool(action[2] > 0.0)
            key_x = bool(action[3] > 0.0)

        self.game.set_ai_input(
            x=x,
            y=y,
            key_z=key_z,
            key_x=key_x,
            current_time=self.current_time
        )

        self.game.update(self.current_time, simulation_only=True)
        self.current_time += self.simulation_dt
        self.step_count += 1

        context = get_game_context(
            self.game.game_state,
            self.current_time,
            (self.game.input_x, self.game.input_y)
        )

        reward = 0.0
        terminated = self.game.is_map_finished(self.current_time)

        # Handle window events every step, even when skipping renders
        if self.render_mode is not None:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.game.running = False

            # Render only every N steps
            if self.step_count % self.render_interval == 0:
                self.game.render(self.current_time)

        return context, reward, terminated, {}

    # ============================================================
    # RENDER
    # ============================================================

    def render(self):
        if self.render_mode is None:
            return
        self.game.render(self.current_time)