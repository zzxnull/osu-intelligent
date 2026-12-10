import argparse
import copy
import json
import shutil
import sys

from datetime import datetime
from pathlib import Path

import gymnasium as gym

from stable_baselines3 import PPO
from stable_baselines3.common.callbacks import CheckpointCallback
from stable_baselines3.common.monitor import Monitor

# --------------------------------------------------
# PATHS
# --------------------------------------------------

AI_DIR = Path(__file__).resolve().parent
ROOT_DIR = AI_DIR.parent

OSUPY_DIR = ROOT_DIR / "osupy"

sys.path.insert(0, str(OSUPY_DIR))

from core.game import Game
from core.beatmap import load_beatmap

from environment.osupy_adapter import OsuPyAdapter
from environment.osupy_env import OsuPyEnv

from agent_config.agent_config import load_agent_config
from rewards.reward_manager import RewardManager


TRAINING_CONFIG_PATH = AI_DIR / "training" / "default.json"

RUNS_DIR = AI_DIR / "runs"


# --------------------------------------------------
# JSON HELPERS
# --------------------------------------------------

def load_json(path):

    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)


def save_json(path, data):

    with open(path, "w", encoding="utf-8") as file:
        json.dump(data, file, indent=4)


# --------------------------------------------------
# EXPERIMENT MANAGEMENT
# --------------------------------------------------

def create_run_directory(name):

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    run_name = f"{name}_{timestamp}"

    run_dir = RUNS_DIR / run_name

    run_dir.mkdir(parents=True, exist_ok=False)

    (run_dir / "configs").mkdir()
    (run_dir / "checkpoints").mkdir()
    (run_dir / "logs").mkdir()

    return run_dir


def save_experiment_configs(run_dir, training_path, agent_path, reward_path):

    config_dir = run_dir / "configs"

    shutil.copy2(
        training_path,
        config_dir / "training.json"
    )

    shutil.copy2(
        agent_path,
        config_dir / "agent.json"
    )

    shutil.copy2(
        reward_path,
        config_dir / "reward.json"
    )


# --------------------------------------------------
# ENVIRONMENT WRAPPERS
# --------------------------------------------------

class FixedBeatmapWrapper(gym.Wrapper):

    """
    Automatically supplies the selected beatmap on every reset.

    This is necessary because Stable-Baselines3 calls reset()
    internally without knowing about our map_data.
    """

    def __init__(self, env, map_data, map_name):

        super().__init__(env)

        self.map_data = map_data
        self.map_name = map_name

    def reset(self, *, seed=None, options=None):

        options = dict(options or {})

        # Use a fresh copy for every episode.
        options["map_data"] = copy.deepcopy(self.map_data)
        options["map_name"] = self.map_name

        return self.env.reset(
            seed=seed,
            options=options
        )


class RewardWrapper(gym.Wrapper):

    """
    Converts gameplay events into training rewards.

    Keeps RewardManager independent from OsuPyEnv.
    """

    def __init__(self, env, reward_manager, game):

        super().__init__(env)

        self.reward_manager = reward_manager
        self.game = game

    def reset(self, *, seed=None, options=None):

        self.reward_manager.reset()

        return self.env.reset(
            seed=seed,
            options=options
        )

    def step(self, action):

        observation, _, terminated, truncated, info = (
            self.env.step(action)
        )

        # Prefer events already supplied through info.
        # Otherwise, drain the game's event queue.
        events = info.get("events")

        if events is None:
            events = self.game.get_events()

        reward, breakdown = self.reward_manager.calculate(events)

        info = dict(info)

        info["events"] = events
        info["reward_breakdown"] = breakdown

        return (
            observation,
            float(reward),
            terminated,
            truncated,
            info
        )


# --------------------------------------------------
# ENVIRONMENT CREATION
# --------------------------------------------------

def create_environment(config, reward_manager, log_path):

    map_path = ROOT_DIR / config["map_path"]

    if not map_path.is_file():
        raise FileNotFoundError(
            f"Beatmap not found: {map_path}"
        )

    # No display and no audio during training.
    game = Game(
        enable_audio=False,
        enable_display=False
    )

    adapter = OsuPyAdapter()

    base_env = OsuPyEnv(
        game=game,
        adapter=adapter,
        simulation_rate=config["simulation_rate"],
        render_mode=None,
        render_interval=1
    )

    map_data = load_beatmap(
        str(map_path),
        game.game_state
    )

    env = FixedBeatmapWrapper(
        base_env,
        map_data,
        map_path.stem
    )

    env = RewardWrapper(
        env,
        reward_manager,
        game
    )

    env = Monitor(
        env,
        filename=str(log_path)
    )

    return env, game


# --------------------------------------------------
# TRAINING
# --------------------------------------------------

def main():

    parser = argparse.ArgumentParser(
        description="Train an osu! agent using PPO."
    )

    parser.add_argument(
        "--timesteps",
        type=int,
        default=None,
        help="Override the configured training timestep count."
    )

    parser.add_argument(
        "--resume",
        type=str,
        default=None,
        help="Resume from an existing PPO checkpoint."
    )

    args = parser.parse_args()

    # --------------------------------------------------
    # LOAD CONFIGURATIONS
    # --------------------------------------------------

    config = load_json(TRAINING_CONFIG_PATH)

    agent_path = AI_DIR / config["agent_config"]
    reward_path = AI_DIR / config["reward_config"]

    agent_config = load_agent_config(agent_path)

    reward_manager = RewardManager.from_file(
        reward_path
    )

    total_timesteps = (
        args.timesteps
        if args.timesteps is not None
        else config["total_timesteps"]
    )

    print("\n========================================")
    print("OSU AI - PPO TRAINING")
    print("========================================")

    print(f"Experiment: {config['name']}")
    print(f"Agent: {agent_config['name']}")
    print(f"Reward profile: {reward_manager.config['name']}")
    print(f"Timesteps: {total_timesteps:,}")
    print(f"Device: CPU")

    # --------------------------------------------------
    # CREATE EXPERIMENT
    # --------------------------------------------------

    run_dir = create_run_directory(config["name"])

    save_experiment_configs(
        run_dir,
        TRAINING_CONFIG_PATH,
        agent_path,
        reward_path
    )

    checkpoint_dir = run_dir / "checkpoints"
    log_path = run_dir / "logs" / "monitor.csv"

    metadata = {
        "name": config["name"],
        "created_at": datetime.now().isoformat(),
        "agent": agent_config["name"],
        "reward_profile": reward_manager.config["name"],
        "total_timesteps": total_timesteps,
        "parent_checkpoint": args.resume
    }

    save_json(
        run_dir / "metadata.json",
        metadata
    )

    # --------------------------------------------------
    # CREATE ENVIRONMENT
    # --------------------------------------------------

    env, game = create_environment(
        config,
        reward_manager,
        log_path
    )

    print("\nEnvironment created.")
    print(f"Observation space: {env.observation_space}")
    print(f"Action space: {env.action_space}")

    # --------------------------------------------------
    # CHECKPOINT CALLBACK
    # --------------------------------------------------

    checkpoint_callback = CheckpointCallback(
        save_freq=config["checkpoint_frequency"],
        save_path=str(checkpoint_dir),
        name_prefix="ppo",
        verbose=1
    )

    # --------------------------------------------------
    # CREATE OR LOAD PPO
    # --------------------------------------------------

    if args.resume:

        checkpoint_path = Path(args.resume)

        if not checkpoint_path.is_file():
            raise FileNotFoundError(
                f"Checkpoint not found: {checkpoint_path}"
            )

        print("\nResuming existing agent...")

        model = PPO.load(
            str(checkpoint_path),
            env=env,
            device="cpu"
        )

    else:

        print("\nCreating new PPO agent...")

        model = PPO(
            policy="MlpPolicy",
            env=env,

            seed=config["seed"],
            device="cpu",

            policy_kwargs={
                "net_arch": [64, 64]
            },

            verbose=1,
            **config["ppo"]
        )

    # --------------------------------------------------
    # START TRAINING
    # --------------------------------------------------

    print("\nStarting training...\n")

    try:

        model.learn(
            total_timesteps=total_timesteps,
            callback=checkpoint_callback,
            reset_num_timesteps=args.resume is None
        )

        # Final checkpoint
        final_path = run_dir / "final_model"

        model.save(str(final_path))

        print("\n========================================")
        print("TRAINING FINISHED")
        print("========================================")

        print(f"Model saved: {final_path}.zip")
        print(f"Experiment: {run_dir}")

    finally:

        env.close()


if __name__ == "__main__":
    main()