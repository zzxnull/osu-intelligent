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
    "total_timesteps": 3000000,
    "checkpoint_frequency": 100000,
    "seed": 42,
    "n_envs": 4,
    "horizon_seconds": None,      # if set: gamma = 1 - 1/(horizon * tick rate)
    "tensorboard": True,
    "lr_schedule": "linear",     # "linear" | "constant"
    "env": {
        "training_mode": "relax",     # "relax" | "standard" | "autopilot"
        "action_mode": "delta",       # "delta" | "absolute"
        "max_upcoming": 5,
        "fine_time": False,           # True for standard mode (own clicks)
        "key_gate": False,            # filter: keys only when a note is due
        "no_retreat": False,          # filter: never move away from next note
        "auto_aim": False,            # playback assist (autopilot)
        "auto_click": False,          # playback assist (relax)
        "script_curve": 0.0,          # autopilot arc in degrees (+ right, - left)
        "episode_seconds": 30,        # random window per episode, 0 = full map
    },
    "maps": {
        "source": "autoplay",         # "autoplay" | "playlist"
        "dir": "osupy/beatmaps",
        "include": [],                # name filters (substring)
        "exclude": [],
        "playlist": "",               # playlist name when source = playlist
        # Same keys as osupy's autoplay_config:
        "autoplay": {
            "min_length": 1, "max_length": 999999,
            "min_od": 0, "max_od": 999,
            "min_difficulty": 0, "max_difficulty": 3.6,
            "min_speed": 0.9, "max_speed": 1.2,
            "allow_ez": True, "allow_nm": True,
            "allow_hr": True, "allow_hd": True,
        },
        "eval_songs": ["Moon-gate", "Balalaika"],   # never trained on
        "eval_mods": [{"speed": 1.0, "mod": "nm"}],
    },
    "viewport": {"publish_every": 2},     # rollouts between live_policy saves, 0 = off
    "snapshots": {"auto_every": 100000, "keep_last": 5},   # steps, 0 = off
    "train": {"lr_decay": True},
    "curriculum": {                       # auto-raise the star cap
        "enabled": False, "threshold": 88.0, "step": 0.3, "cap": 6.0,
        "max_ghost": 99.0,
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
    audio=False,
    game=None,
):
    """
    split      : "train" -> random windows of training maps
                 "eval"  -> held-out maps, full length, in order
    render     : None | "realtime" | "fast"
    sequential : list of MapSpec to play in order (e.g. one specific map)
    """
    agent = load_agent_config(AI_DIR / cfg["agent_config"])
    move = agent["movement"]

    game = game or Game(enable_audio=audio, enable_display=render is not None)

    reward_manager = RewardManager.from_file(AI_DIR / cfg["reward_config"])

    env_cfg = cfg["env"]

    adapter = OsuPyAdapter(
        max_upcoming=env_cfg["max_upcoming"],
        velocity_scale=move["max_cursor_speed"],
        fine_time=env_cfg.get("fine_time", False),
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
        key_gate=env_cfg.get("key_gate", False),
        no_retreat=env_cfg.get("no_retreat", False),
        auto_aim=env_cfg.get("auto_aim", False),
        auto_click=env_cfg.get("auto_click", False),
        limit_kps=agent.get("tapping", {}).get("limit_kps", 0.0),
        script_curve=env_cfg.get("script_curve", 0.0),
    )

    if split == "train":
        specs, mode, seconds = None, "random", env_cfg["episode_seconds"]
    else:
        specs = pool.eval_specs()[: cfg["eval"]["max_maps"]]
        mode, seconds = "sequential", 0

    if sequential is not None:
        specs, mode, seconds = sequential, "sequential", 0

    env = MapSamplerWrapper(
        env, pool=pool, specs=specs, mode=mode,
        episode_seconds=seconds, seed=seed,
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
