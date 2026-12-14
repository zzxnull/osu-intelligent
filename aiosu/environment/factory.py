"""
Single place that builds the environment stack from a training config, so
training, playback and evaluation always use IDENTICAL settings.

    OsuPyEnv -> MapSamplerWrapper -> RewardWrapper
"""
import copy
import json
import sys
from pathlib import Path

AI_DIR = Path(__file__).resolve().parents[1]
ROOT_DIR = AI_DIR.parent
sys.path.insert(0, str(ROOT_DIR / "osupy"))
sys.path.insert(0, str(AI_DIR))

from core.game import Game

from agent_config.agent_config import load_agent_config
from environment.map_pool import MapPool, MapSamplerWrapper
from environment.osupy_adapter import OsuPyAdapter
from environment.osupy_env import OsuPyEnv
from rewards.reward_manager import RewardManager
from wrappers.reward_wrapper import RewardWrapper

DEFAULTS = {
    "name": "run",
    "agent_config": "agents/configs/default.json",
    "reward_config": "rewards/relax.json",
    "simulation_rate": 60,
    "total_timesteps": 500000,
    "checkpoint_frequency": 100000,
    "seed": 42,
    "n_envs": 4,
    "tensorboard": True,
    "lr_schedule": "linear",     # "linear" | "constant"
    "env": {
        "training_mode": "relax",     # "relax" | "standard"
        "action_mode": "delta",       # "delta" | "absolute"
        "max_upcoming": 5,
        "episode_seconds": 30,        # random window per episode, 0 = full map
    },
    "maps": {
        "dir": "osupy/beatmaps",
        "include": [],
        "exclude": [],
        "max_jump_speed": 700,        # p95 px/s between objects (difficulty)
        "eval_songs": ["Moon-gate", "Balalaika"],   # never trained on
    },
    "eval": {
        "frequency": 50000,           # timesteps, 0 = off
        "max_maps": 4,
    },
    "policy": {"net_arch": [128, 128], "log_std_init": -1.0},
    "ppo": {
        "learning_rate": 0.0003,
        "n_steps": 2048,
        "batch_size": 256,
        "n_epochs": 10,
        "gamma": 0.99,
        "gae_lambda": 0.95,
        "clip_range": 0.2,
        "ent_coef": 0.0,
    },
}


def _merge(base, override):
    out = copy.deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _merge(out[key], value)
        else:
            out[key] = value
    return out


def load_training_config(path):
    with open(path, "r", encoding="utf-8") as file:
        raw = json.load(file)

    # Backward compatibility with the old single-map config.
    if "map_path" in raw and "maps" not in raw:
        raw["maps"] = {"files": [raw["map_path"]], "eval_songs": []}

    return _merge(DEFAULTS, raw)


def build_pool(cfg):
    return MapPool.from_config(cfg["maps"], ROOT_DIR)


def build_env(
    cfg,
    pool,
    split="train",
    seed=None,
    render=None,
    sequential=None,
):
    """
    split      : "train" -> random windows of training maps
                 "eval"  -> held-out maps, full length, in order
    render     : None | "realtime" | "fast"
    sequential : override sampler mode (e.g. play one specific map)
    """
    agent = load_agent_config(AI_DIR / cfg["agent_config"])
    move = agent["movement"]

    game = Game(enable_audio=False, enable_display=render is not None)

    reward_manager = RewardManager.from_file(AI_DIR / cfg["reward_config"])

    env_cfg = cfg["env"]

    adapter = OsuPyAdapter(
        max_upcoming=env_cfg["max_upcoming"],
        velocity_scale=move["max_cursor_speed"],
    )

    env = OsuPyEnv(
        game=game,
        adapter=adapter,
        simulation_rate=cfg["simulation_rate"],
        render_mode=render,
        training_mode=env_cfg["training_mode"],
        action_mode=env_cfg["action_mode"],
        max_cursor_speed=move["max_cursor_speed"],
        max_acceleration=move["max_acceleration"],
    )

    if split == "train":
        entries, mode, seconds = pool.train, "random", env_cfg["episode_seconds"]
    else:
        entries, mode, seconds = pool.eval, "sequential", 0
        entries = entries[: cfg["eval"]["max_maps"]]

    if sequential is not None:
        entries, mode, seconds = sequential, "sequential", 0

    env = MapSamplerWrapper(
        env, entries, mode=mode, episode_seconds=seconds, seed=seed
    )
    env = RewardWrapper(
        env, reward_manager, game, max_cursor_speed=move["max_cursor_speed"]
    )
    return env


def make_env_fn(cfg, split, rank, seed):
    """Picklable thunk for SubprocVecEnv / DummyVecEnv."""

    def _init():
        pool = build_pool(cfg)
        return build_env(cfg, pool, split=split, seed=seed + rank)

    return _init
