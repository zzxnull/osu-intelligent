from pathlib import Path
from collections import Counter
import numpy as np

from environment.osupy_adapter import OsuPyAdapter
from environment.osupy_env import OsuPyEnv


# --------------------------------------------------
# SETTINGS
# --------------------------------------------------

ROOT_DIR = Path(__file__).resolve().parents[1]
OSUPY_DIR = ROOT_DIR / "osupy"

from core.game import Game
from core.beatmap import load_beatmap  # Adjust to your actual importer location

map_path = OSUPY_DIR / "beatmaps" / "Foreground Eclipse - From Under Cover (Caught Up In A Love Song) [Akitoshi's Extreme].txt"

SIMULATION_RATE = 120

# None = headless
# "fast" = render without limiting simulation speed
# "realtime" = render at simulation speed
RENDER_MODE = "realtime"

RENDER_INTERVAL = 1

# Simple test agent: aims at the center and never clicks.
# This should generate misses and lets us test miss events.
TEST_ACTION = np.array([0.5, 0.5, 0.0, 0.0], dtype=np.float32)


# --------------------------------------------------
# INITIALIZATION
# --------------------------------------------------

def create_environment():
    game = Game(
        enable_audio=False,
        enable_display=RENDER_MODE is not None
    )

    adapter = OsuPyAdapter()

    env = OsuPyEnv(
        game=game,
        adapter=adapter,
        simulation_rate=SIMULATION_RATE,
        render_mode=RENDER_MODE,
        render_interval=RENDER_INTERVAL
    )

    map_data = load_beatmap(str(map_path), game.game_state)

    observation, info = env.reset(
        options={
            "map_data": map_data,
            "map_name": map_path.stem
        }
    )

    return game, env, observation


# --------------------------------------------------
# EVENT DISPLAY
# --------------------------------------------------

def display_event(event):
    event_type = event["type"]

    if event_type == "circle_hit":
        print(
            f"[HIT] Circle #{event['object_index']} | "
            f"Result: {event['result']} | "
            f"Timing: {event['timing_error']:+.1f}ms"
        )

    elif event_type == "slider_start":
        print(
            f"[SLIDER START] #{event['object_index']} | "
            f"Result: {event['result']} | "
            f"Timing: {event['timing_error']:+.1f}ms"
        )

    elif event_type == "slider_complete":
        print(
            f"[SLIDER COMPLETE] #{event['object_index']} | "
            f"Tracking: {event['quality']:.1%}"
        )

    elif event_type == "slider_break":
        print(
            f"[SLIDER BREAK] #{event['object_index']} | "
            f"Tracking: {event['quality']:.1%}"
        )

    elif event_type == "object_miss":
        print(
            f"[MISS] {event['object_type']} "
            f"#{event['object_index']}"
        )

    elif event_type in ("key_press", "key_release"):
        print(
            f"[{event_type.upper()}] "
            f"{event['key']}"
        )

    else:
        print(f"[UNKNOWN EVENT] {event}")


# --------------------------------------------------
# MAIN TEST
# --------------------------------------------------

def main():
    if not map_path.exists():
        raise FileNotFoundError(f"Beatmap not found: {map_path}")

    game, env, observation = create_environment()

    event_counts = Counter()
    total_steps = 0

    print("\nStarting event test...")
    print(f"Map: {map_path.name}")
    print(f"Render mode: {RENDER_MODE}")
    print("-" * 50)

    try:
        terminated = False
        truncated = False

        while not terminated and not truncated:
            observation, reward, terminated, truncated, info = env.step(
                TEST_ACTION
            )

            total_steps += 1

            # Retrieve events generated during this step.
            events = game.get_events()

            for event in events:
                event_counts[event["type"]] += 1
                display_event(event)

    finally:
        env.close()

    # --------------------------------------------------
    # RESULTS
    # --------------------------------------------------

    print("\n" + "=" * 50)
    print("EVENT TEST RESULTS")
    print("=" * 50)

    print(f"Total simulation steps: {total_steps}")
    print(f"Total events: {sum(event_counts.values())}")

    if event_counts:
        for event_type, count in sorted(event_counts.items()):
            print(f"{event_type:<20} {count}")
    else:
        print("No events were generated.")

    print("=" * 50)


if __name__ == "__main__":
    main()