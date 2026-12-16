"""
Evaluate a trained agent on whole maps (deterministic, headless).

    python test09_evaluation.py                       # held-out songs
    python test09_evaluation.py --split train         # training maps
    python test09_evaluation.py --map "Bad Apple"     # any beatmap by name
    python test09_evaluation.py --run runs/<name> --model final
"""
import argparse
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np

AI_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(AI_DIR))

from stable_baselines3 import PPO

from playback import (
    add_filter_args, apply_filter_args,
    ROOT_DIR, build_env, build_pool, find_specs, load_run, resolve_run,
)


def play_map(model, cfg, pool, entry):
    env = build_env(cfg, pool, sequential=[entry], seed=0)
    obs, _ = env.reset()

    counts = Counter()
    speeds = []
    total_reward = 0.0

    while True:
        action, _ = model.predict(obs, deterministic=True)
        obs, reward, terminated, truncated, info = env.step(action)
        total_reward += reward
        speeds.append(float(np.linalg.norm(env.unwrapped.velocity)))
        for event in info["events"]:
            counts[event["type"]] += 1
        if terminated or truncated:
            break

    env.close()
    return {
        "name": entry.label(),
        "reward": total_reward,
        "accuracy": info["accuracy"],
        "300": info["count_300"],
        "100": info["count_100"],
        "50": info["count_50"],
        "miss": info["misses"],
        "combo": info["max_combo"],
        "slider_ok": counts["slider_complete"],
        "slider_break": counts["slider_break"],
        "avg_speed": float(np.mean(speeds)),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", default=None)
    parser.add_argument("--model", choices=["best", "final"], default="best")
    parser.add_argument("--split", choices=["eval", "train"], default="eval")
    parser.add_argument("--map", default=None)
    parser.add_argument("--max-maps", type=int, default=None)
    parser.add_argument("--speed", type=float, default=1.0)
    parser.add_argument("--mod", choices=["ez", "nm", "hr"], default="nm")
    parser.add_argument("--hd", action="store_true")
    add_filter_args(parser)
    args = parser.parse_args()

    run_dir = resolve_run(args.run)
    cfg, model_path = load_run(run_dir, args.model)
    apply_filter_args(cfg, args)
    print(f"Run: {run_dir.name} | model: {model_path.name}")

    model = PPO.load(str(model_path), device="cpu")
    pool = build_pool(cfg)

    if args.map:
        entries = find_specs(ROOT_DIR, args.map, args.speed, args.mod, int(args.hd))
    elif args.split == "eval":
        entries = pool.eval_specs()
    else:  # a reproducible autoplay-style session on training maps
        import numpy as np_
        rng = np_.random.default_rng(123)
        entries = [pool.sample_train(rng) for _ in range(args.max_maps or 8)]
    if args.max_maps:
        entries = entries[: args.max_maps]
    if not entries:
        raise SystemExit("No maps to evaluate.")

    start = time.perf_counter()
    rows = [play_map(model, cfg, pool, e) for e in entries]

    print(f"\n{'map':58} {'acc%':>6} {'300':>4} {'100':>4} {'50':>3} "
          f"{'miss':>4} {'combo':>5} {'sl ok/brk':>9} {'px/s':>5}")
    for r in rows:
        print(f"{r['name'][-70:]:70} {r['accuracy']:6.1f} {r['300']:4d} "
              f"{r['100']:4d} {r['50']:3d} {r['miss']:4d} {r['combo']:5d} "
              f"{r['slider_ok']:4d}/{r['slider_break']:<4d} {r['avg_speed']:5.0f}")

    print(f"\nMean accuracy: {np.mean([r['accuracy'] for r in rows]):.2f}% "
          f"over {len(rows)} maps ({time.perf_counter() - start:.0f}s)")


if __name__ == "__main__":
    main()
