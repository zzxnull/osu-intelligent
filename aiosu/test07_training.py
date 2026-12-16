"""
PPO training for the osu! agent.

    python test07_training.py                       # uses training/default.json
    python test07_training.py --config training/foo.json
    python test07_training.py --timesteps 200000
    python test07_training.py --resume runs/<run>/final_model.zip
    python test07_training.py --list-maps           # show train/eval maps and exit

Curriculum: train on easy maps, then resume on harder ones by raising
"maps.max_jump_speed" in a new config and passing --resume.
"""
import argparse
import json
import shutil
import sys
from collections import deque
from datetime import datetime
from pathlib import Path

import numpy as np

from stable_baselines3 import PPO
from stable_baselines3.common.callbacks import BaseCallback, CheckpointCallback
from stable_baselines3.common.vec_env import (
    DummyVecEnv,
    SubprocVecEnv,
    VecMonitor,
)

AI_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(AI_DIR))

from environment.factory import (
    build_env,
    build_pool,
    load_training_config,
    make_env_fn,
)
from wrappers.reward_wrapper import EPISODE_INFO_KEYS

DEFAULT_CONFIG = AI_DIR / "training" / "default.json"
RUNS_DIR = AI_DIR / "runs"


# --------------------------------------------------
# CALLBACKS
# --------------------------------------------------

class EpisodeStatsCallback(BaseCallback):
    """Logs rolling accuracy / misses / combo of finished episodes."""

    def __init__(self, window=100):
        super().__init__()
        self.stats = {k: deque(maxlen=window) for k in EPISODE_INFO_KEYS}

    def _on_step(self):
        for info in self.locals["infos"]:
            episode = info.get("episode")
            if episode is None:
                continue
            for key in EPISODE_INFO_KEYS:
                if key in episode:
                    self.stats[key].append(episode[key])
        return True

    def _on_rollout_end(self):
        for key, values in self.stats.items():
            if values:
                self.logger.record(f"game/{key}", float(np.mean(values)))


def run_episode(model, env):
    obs, _ = env.reset()
    total = 0.0
    while True:
        action, _ = model.predict(obs, deterministic=True)
        obs, reward, terminated, truncated, info = env.step(action)
        total += reward
        if terminated or truncated:
            return total, info


class HeldOutEvalCallback(BaseCallback):
    """
    Plays the held-out songs (never seen in training) with deterministic
    actions, logs the results and keeps the best model.
    """

    def __init__(self, eval_env, frequency, save_dir):
        super().__init__()
        self.eval_env = eval_env
        self.frequency = frequency
        self.save_dir = Path(save_dir)
        self.last_eval = 0
        self.best_accuracy = -1.0
        self.history_path = self.save_dir / "eval_history.csv"

    def _on_step(self):
        if self.frequency <= 0:
            return True
        if self.num_timesteps - self.last_eval < self.frequency:
            return True
        self.last_eval = self.num_timesteps
        self.evaluate()
        return True

    def evaluate(self):
        rewards, accs, misses, combos, ghosts = [], [], [], [], []

        for _ in range(len(self.eval_env.env.specs)):
            reward, info = run_episode(self.model, self.eval_env)
            rewards.append(reward)
            accs.append(info["accuracy"])
            misses.append(info["misses"])
            combos.append(info["max_combo"])
            ghosts.append(info["ghost_per_object"])

        acc = float(np.mean(accs))
        ghost = float(np.mean(ghosts))
        # Best-model score: accuracy, minus 10 points per ghost click / object
        score = acc - 10.0 * ghost
        self.logger.record("eval/ghost_per_object", ghost)
        self.logger.record("eval/reward", float(np.mean(rewards)))
        self.logger.record("eval/accuracy", acc)
        self.logger.record("eval/misses", float(np.mean(misses)))
        self.logger.record("eval/max_combo", float(np.mean(combos)))

        print(
            f"\n[eval @ {self.num_timesteps:,}] held-out accuracy "
            f"{acc:.1f}% | misses {np.mean(misses):.0f} | "
            f"ghost clicks/object {ghost:.2f} | score {score:.1f}"
        )

        new_file = not self.history_path.exists()
        with open(self.history_path, "a", encoding="utf-8") as f:
            if new_file:
                f.write("timesteps,accuracy,misses,max_combo,reward,ghost_per_object\n")
            f.write(f"{self.num_timesteps},{acc:.3f},{np.mean(misses):.2f},"
                    f"{np.mean(combos):.1f},{np.mean(rewards):.2f},{ghost:.3f}\n")

        if score > self.best_accuracy:
            self.best_accuracy = score
            self.model.save(str(self.save_dir / "best_model"))
            print("  new best model saved")


# --------------------------------------------------
# HELPERS
# --------------------------------------------------

def warm_start(model, path):
    """
    Copy a trained policy into `model`, even if the action head is bigger
    (relax 2 outputs -> standard 4 outputs): matching weights are copied,
    the extra outputs keep their fresh initialisation.
    """
    import torch

    source = PPO.load(path, device="cpu").policy.state_dict()
    target = model.policy.state_dict()

    with torch.no_grad():
        for key, value in target.items():
            if key not in source:
                continue
            src = source[key]
            if src.shape == value.shape:
                value.copy_(src)
            else:
                part = tuple(
                    slice(0, min(a, b)) for a, b in zip(src.shape, value.shape)
                )
                value[part] = src[part]
                # New INPUT columns (e.g. fine_time) start at zero so the
                # warm-started policy behaves exactly like the old one.
                if value.ndim == 2 and value.shape[1] > src.shape[1]:
                    value[:, src.shape[1]:] = 0.0
                print(f"  partial copy {key}: {tuple(src.shape)} -> {tuple(value.shape)}")
    model.policy.load_state_dict(target)


def create_run_directory(name):
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_dir = RUNS_DIR / f"{name}_{stamp}"
    for sub in ("", "configs", "checkpoints", "logs"):
        (run_dir / sub).mkdir(parents=True, exist_ok=(sub != ""))
    return run_dir


def main():
    parser = argparse.ArgumentParser(description="Train an osu! agent (PPO).")
    parser.add_argument("--config", default=str(DEFAULT_CONFIG))
    parser.add_argument("--timesteps", type=int, default=None)
    parser.add_argument("--n-envs", type=int, default=None)
    parser.add_argument("--resume", type=str, default=None)
    parser.add_argument("--init-from", type=str, default=None,
                        help="warm start from a model (e.g. relax -> standard)")
    parser.add_argument("--list-maps", action="store_true")
    args = parser.parse_args()

    config_path = Path(args.config)
    cfg = load_training_config(config_path)

    if args.n_envs is not None:
        cfg["n_envs"] = args.n_envs

    total_timesteps = args.timesteps or cfg["total_timesteps"]

    pool = build_pool(cfg)

    if args.list_maps:
        print(pool.summary())
        print("\nEVAL EPISODES (held-out songs):")
        for s in pool.eval_specs():
            print("  ", s.label())
        print("\nTRAIN SAMPLES (10 random draws, like one autoplay session):")
        rng = np.random.default_rng(0)
        for _ in range(10):
            print("  ", pool.sample_train(rng).label())
        return

    print("\n========================================")
    print("OSU AI - PPO TRAINING")
    print("========================================")
    print(f"Experiment : {cfg['name']}")
    print(f"Mode       : {cfg['env']['training_mode']} / "
          f"{cfg['env']['action_mode']}")
    print(f"Reward     : {cfg['reward_config']}")
    print(f"Timesteps  : {total_timesteps:,}  ({cfg['n_envs']} envs)")
    print(pool.summary())

    # ---- run directory ----
    run_dir = create_run_directory(cfg["name"])
    shutil.copy2(config_path, run_dir / "configs" / "training.json")
    shutil.copy2(AI_DIR / cfg["agent_config"], run_dir / "configs" / "agent.json")
    shutil.copy2(AI_DIR / cfg["reward_config"], run_dir / "configs" / "reward.json")
    # Fully resolved config (defaults filled in): play/eval read this one.
    with open(run_dir / "configs" / "resolved.json", "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=4)
    with open(run_dir / "metadata.json", "w", encoding="utf-8") as f:
        json.dump(
            {
                "name": cfg["name"],
                "created_at": datetime.now().isoformat(),
                "total_timesteps": total_timesteps,
                "parent_checkpoint": args.resume,
            },
            f,
            indent=4,
        )

    # ---- environments ----
    n_envs = cfg["n_envs"]
    fns = [make_env_fn(cfg, "train", rank, cfg["seed"]) for rank in range(n_envs)]
    vec = SubprocVecEnv(fns) if n_envs > 1 else DummyVecEnv(fns)
    vec = VecMonitor(
        vec,
        filename=str(run_dir / "logs" / "monitor.csv"),
        info_keywords=EPISODE_INFO_KEYS,
    )

    eval_env = build_env(cfg, pool, split="eval", seed=cfg["seed"] + 999)

    print(f"Observation: {vec.observation_space.shape} | "
          f"Action: {vec.action_space.shape}")

    # ---- model ----
    if args.resume:
        print(f"\nResuming from {args.resume}")
        model = PPO.load(args.resume, env=vec, device="cpu")
    else:
        tb = str(run_dir / "tb") if cfg["tensorboard"] else None

        ppo_kwargs = dict(cfg["ppo"])
        if cfg["lr_schedule"] == "linear":
            base_lr = ppo_kwargs["learning_rate"]
            # progress_remaining goes 1.0 -> 0.0 over the training run
            ppo_kwargs["learning_rate"] = lambda p: base_lr * max(p, 0.05)

        model = PPO(
            "MlpPolicy",
            vec,
            seed=cfg["seed"],
            device="cpu",
            policy_kwargs={
                "net_arch": cfg["policy"]["net_arch"],
                "log_std_init": cfg["policy"]["log_std_init"],
            },
            tensorboard_log=tb,
            verbose=1,
            **ppo_kwargs,
        )

    if args.init_from:
        print(f"\nWarm start from {args.init_from}")
        warm_start(model, args.init_from)

    callbacks = [
        CheckpointCallback(
            save_freq=max(cfg["checkpoint_frequency"] // n_envs, 1),
            save_path=str(run_dir / "checkpoints"),
            name_prefix="ppo",
        ),
        EpisodeStatsCallback(),
        HeldOutEvalCallback(eval_env, cfg["eval"]["frequency"], run_dir),
    ]

    print("\nStarting training (CTRL+C stops and saves)...\n")

    interrupted = False
    try:
        model.learn(
            total_timesteps=total_timesteps,
            callback=callbacks,
            reset_num_timesteps=args.resume is None,
            tb_log_name="ppo",
        )
    except KeyboardInterrupt:
        interrupted = True
        print("\nInterrupted, saving...")
    finally:
        model.save(str(run_dir / "final_model"))
        print("\n========================================")
        print("TRAINING INTERRUPTED" if interrupted else "TRAINING FINISHED")
        print("========================================")
        print(f"Run     : {run_dir}")
        print(f"Steps   : {model.num_timesteps:,}")
        vec.close()
        eval_env.close()


if __name__ == "__main__":
    main()
