# ai/environment/osupy_env.py
import numpy as np
from environment.base_env import BaseGameEnv

class OsuPyEnv(BaseGameEnv):
    """
    Gymnasium environment for training an AI to play OsuPy.

    Connects the generic AI framework to the OsuPy game.
    """

    def __init__(
        self,
        game,
        adapter,
        simulation_rate=120,
        max_episode_steps=100000,
    ):
        super().__init__(
            adapter=adapter,
            max_episode_steps=max_episode_steps,
        )

        self.game = game

        # Fixed simulation timestep.
        # 120 updates per second = approximately 8.33 ms per step.
        self.simulation_dt = 1000.0 / simulation_rate

    # ============================================================
    # RESET
    # ============================================================

    def _reset_game(self, seed=None, options=None):

        # Reset the game and load an episode/beatmap.
        self.game.reset(seed=seed, options=options)

        # [FORCE, even if settings preset take care of it] Disable human keyboard/mouse input
        self.game.game_state.settings["human_input"] = False

        context = self.game.get_context()

        info = {}

        return context, info

    # ============================================================
    # STEP
    # ============================================================

    def _step_game(self, action):

        # 1. Decode AI action
        x = float(action[0])
        y = float(action[1])

        key_z = bool(action[2] >= 0.5)
        key_x = bool(action[3] >= 0.5)

        # 2. Apply AI input
        self.game.set_ai_input(
            x=x,
            y=y,
            key_z=key_z,
            key_x=key_x,
        )

        # 3. Advance simulation
        self.game.update_simulation(self.simulation_dt)

        # 4. Get updated game context
        context = self.game.get_context()

        # 5. Calculate reward
        reward = self.game.calculate_ai_reward()

        # 6. Check episode completion
        terminated = self.game.is_finished()

        info = {}

        return context, reward, terminated, info