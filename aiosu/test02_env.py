from pathlib import Path

from environment.osupy_env import OsuPyEnv
from environment.osupy_adapter import OsuPyAdapter

ROOT_DIR = Path(__file__).resolve().parents[1]
OSUPY_DIR = ROOT_DIR / "osupy"

from core.game import Game
from core.beatmap import load_beatmap  # Adjust to your actual importer location

game = Game(
    enable_audio=False,
    enable_display=False
)

adapter = OsuPyAdapter()
env = OsuPyEnv(
    game=game,
    adapter=adapter,
    simulation_rate=120,
    render_mode="realtime", # or None, "realtime", "fast"
    render_interval=4
)

map_path = OSUPY_DIR / "beatmaps" / "Foreground Eclipse - From Under Cover (Caught Up In A Love Song) [Akitoshi's Extreme].txt"

map_data = load_beatmap(map_path, game.game_state)

objects = map_data["objects"]
print("First object:", objects[0]["time"], "ms")
print("Last object:", objects[-1]["time"], "ms")
print("Map duration:", objects[-1]["end_time"] if objects[-1]["type"] == "slider" else objects[-1]["time"])

observation, info = env.reset(
    options={
        "map_data": map_data,
        "map_name": "AI Test"
    }
)

print("Observation shape:", observation.shape)
print("Observation dtype:", observation.dtype)

total_steps = 120 * 10  # 10 seconds

for step in range(total_steps):
    action = [0.5, 0.5, 0.0, 0.0]

    observation, reward, terminated, truncated, info = env.step(action)

    if step % 120 == 0:
        print(
            f"Time: {env.current_time / 1000:.1f}s | "
            f"Combo: {game.game_state.combo} | "
            f"Misses: {game.game_state.misses}"
        )

    if terminated or truncated:
        print("Episode finished!")
        break

env.close()