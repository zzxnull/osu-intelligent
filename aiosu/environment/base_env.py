# ai/environment/base_env.py

import gymnasium as gym
import numpy as np

from abc import ABC, abstractmethod


class BaseGameEnv(gym.Env, ABC):
    """
    Generic Gymnasium environment for game-playing agents.

    This class defines the common interface between an AI agent
    and a game, independently of the game being used.

    Each game must implement its own reset and simulation logic.
    """

    metadata = {"render_modes": []}

    def __init__(
        self,
        adapter,
        max_episode_steps=10000,
        action_dim=4,
    ):
        super().__init__()

        self.adapter = adapter

        # Maximum number of simulation steps per episode.
        self.max_episode_steps = max_episode_steps

        self.current_step = 0

        # Observation space is defined by the game's adapter.
        self.observation_space = adapter.observation_space

        # AI actions (all in [-1, 1]), see OsuPyEnv for the exact meaning:
        # [0] Cursor X (absolute position OR velocity, depending on action_mode)
        # [1] Cursor Y
        # [2] Key Z  (> 0 = pressed)   -- only when action_dim == 4
        # [3] Key X  (> 0 = pressed)   -- only when action_dim == 4

        self.action_space = gym.spaces.Box(
            low=-1.0,
            high=1.0,
            shape=(action_dim,),
            dtype=np.float32,
        )

    # ============================================================
    # RESET
    # ============================================================

    def reset(self, seed=None, options=None):
        """
        Starts a new episode.

        Returns:
            observation: Initial numerical game state.
            info: Additional episode information.
        """

        super().reset(seed=seed)

        self.current_step = 0

        # Reset the actual game.
        context, info = self._reset_game(seed, options)

        observation = self.adapter.encode(context)

        return observation, info

    # ============================================================
    # STEP
    # ============================================================

    def step(self, action):
        """
        Executes one AI action.

        Returns:
            observation
            reward
            terminated
            truncated
            info
        """

        # Ensure action has the correct format.
        action = np.asarray(action, dtype=np.float32)

        action = np.clip(action, -1.0, 1.0)

        # Execute one simulation step in the game.
        context, reward, terminated, info = self._step_game(action)

        self.current_step += 1

        # Episode timeout.
        truncated = self.current_step >= self.max_episode_steps

        observation = self.adapter.encode(context)

        return (
            observation,
            float(reward),
            bool(terminated),
            bool(truncated),
            info,
        )

    # ============================================================
    # GAME-SPECIFIC METHODS
    # ============================================================

    @abstractmethod
    def _reset_game(self, seed=None, options=None):
        """
        Resets the actual game.

        Must return:
            context: Output of get_game_context()
            info: Additional information
        """
        pass

    @abstractmethod
    def _step_game(self, action):
        """
        Applies the AI action and advances the game simulation.

        Must return:
            context: Updated game context
            reward: Reward obtained from the action
            terminated: Whether the episode has ended
            info: Additional information
        """
        pass