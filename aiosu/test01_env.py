import numpy as np

from environment.osupy_adapter import OsuPyAdapter
from environment.osupy_env import OsuPyEnv

# Import osupy/core/game_context
import sys
from pathlib import Path

# Find osu-intelligent/
ROOT_DIR = Path(__file__).resolve().parents[1]

# Add osupy/ to Python's import paths
OSUPY_DIR = ROOT_DIR / "osupy"
sys.path.insert(0, str(OSUPY_DIR))

# Import your game and beatmap loader
from core.game import Game
from core.beatmap import load_beatmap
from core.hit_objects import create_circle

game = Game(enable_audio=False)
adapter = OsuPyAdapter()

env = OsuPyEnv(
    game=game,
    adapter=adapter
)

# Load a beatmap
map_path = (
    OSUPY_DIR
    / "beatmaps"
    / "Foreground Eclipse - From Under Cover (Caught Up In A Love Song) [Akitoshi's Extreme].txt"
)

print(map_path)
print(map_path.exists())

map_data = load_beatmap(map_path, game.game_state)

# Reset environment
observation, info = env.reset(
    options={
        "map_data": map_data,
        "map_name": "Test Map"
    }
)

print("Observation shape:", observation.shape)
print("Observation dtype:", observation.dtype)
print("Observation:", observation)

# Simulate 10 steps
for i in range(10):
    # action = env.action_space.sample()

    # Test cursor movement
    action = np.array([0.75, 0.25, 0.0, 0.0], dtype=np.float32)

    observation, reward, terminated, truncated, info = env.step(action)

    print("Expected cursor:", (384.0, 96.0))
    print(f"Actual cursor: {game.input_x}, {game.input_y}")

    print(
        f"Step {i}: reward={reward}, "
        f"terminated={terminated}, truncated={truncated}"
    )

    if terminated or truncated:
        break

print("###############################################################")

test_map = {
    "objects": [
        create_circle(256, 192, 0, False, 1, 0)
    ],
    "circle_radius": 32,
    "approach_time": 1000,
    "hit_window": [79.5, 139.5, 199.5]
}

env.reset(options={"map_data": test_map, "map_name": "Input Test"})

action = np.array([0.5, 0.5, 1.0, 0.0], dtype=np.float32)

env.step(action)

obj = game.game_state.objects[0]

print("Cursor:", game.input_x, game.input_y)
print("Circle hit:", obj["hit"])
print("Combo:", game.game_state.combo)
print("Misses:", game.game_state.misses)

env.close()
game.running = False