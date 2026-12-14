"""
Watch a trained agent play.

    python test08_play.py                          # newest run, best model, a held-out map
    python test08_play.py --run runs/<name> --map "Moon-gate"
    python test08_play.py --model final
"""
import argparse
import sys
from pathlib import Path

AI_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(AI_DIR))

from stable_baselines3 import PPO

from playback import (
    ROOT_DIR, build_env, build_pool, find_entries, load_run, resolve_run,
)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", default=None)
    parser.add_argument("--model", choices=["best", "final"], default="best")
    parser.add_argument("--map", default=None,
                        help="substring of a beatmap filename (default: first held-out map)")
    parser.add_argument("--fast", action="store_true",
                        help="don't limit to real time")
    args = parser.parse_args()

    run_dir = resolve_run(args.run)
    cfg, model_path = load_run(run_dir, args.model)
    print(f"Run: {run_dir.name} | model: {model_path.name}")

    model = PPO.load(str(model_path), device="cpu")

    pool = build_pool(cfg)
    entries = find_entries(ROOT_DIR, args.map)[:1] if args.map else pool.eval[:1]
    if not entries:
        raise SystemExit(f"No beatmap matches '{args.map}'")
    print(f"Map: {entries[0].name}")

    env = build_env(
        cfg, pool, sequential=entries,
        render="fast" if args.fast else "realtime",
    )

    obs, _ = env.reset()
    print("CTRL+C to stop.")
    try:
        while True:
            action, _ = model.predict(obs, deterministic=True)
            obs, _, terminated, truncated, info = env.step(action)
            if terminated or truncated:
                break
    except KeyboardInterrupt:
        pass
    finally:
        env.close()

    if "accuracy" in info:
        print(f"Accuracy {info['accuracy']:.1f}% | misses {info['misses']} "
              f"| max combo {info['max_combo']}")


if __name__ == "__main__":
    main()
