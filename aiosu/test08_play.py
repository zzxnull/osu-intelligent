from pathlib import Path
import sys

import gymnasium as gym
from stable_baselines3 import PPO

# --------------------------------------------------
# PATHS
# --------------------------------------------------

AI_DIR = Path(__file__).resolve().parent
ROOT_DIR = AI_DIR.parent
OSUPY_DIR = ROOT_DIR / "osupy"

sys.path.insert(0, str(AI_DIR))
sys.path.insert(0, str(OSUPY_DIR))

# --------------------------------------------------
# PROJECT IMPORTS
# --------------------------------------------------

from core.game import Game
from core.beatmap import load_beatmap

from environment.osupy_adapter import OsuPyAdapter
from environment.osupy_env import OsuPyEnv


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

MODEL_PATH = (
    AI_DIR
    / "runs"
    / "baseline_20261210_122124"
    / "final_model.zip"
)

MAP_PATH = (
    ROOT_DIR
    / "osupy"
    / "beatmaps"
    / "Foreground Eclipse - From Under Cover (Caught Up In A Love Song) [Akitoshi's Extreme].txt"
)

SIMULATION_RATE = 120


# --------------------------------------------------
# MAIN
# --------------------------------------------------

def main():

    print("Loading PPO model...")
    model = PPO.load(str(MODEL_PATH), device="cpu")

    print("Creating game...")

    game = Game(
        enable_audio=False,
        enable_display=True
    )

    adapter = OsuPyAdapter()

    env = OsuPyEnv(
        game=game,
        adapter=adapter,
        simulation_rate=SIMULATION_RATE,
        render_mode="realtime",
        render_interval=1
    )

    print("Loading beatmap...")

    map_data = load_beatmap(
        str(MAP_PATH),
        game.game_state
    )

    obs, info = env.reset(
        options={
            "map_data": map_data,
            "map_name": "AI Playback"
        }
    )

    print("AI is playing! Close the game window to stop.")

    try:

        while True:

            action, _ = model.predict(
                obs,
                deterministic=True
            )

            obs, reward, terminated, truncated, info = env.step(action)

            if terminated or truncated:
                break

    except KeyboardInterrupt:
        print("Playback interrupted.")

    finally:
        env.close()

    print("Playback finished.")


if __name__ == "__main__":
    main()