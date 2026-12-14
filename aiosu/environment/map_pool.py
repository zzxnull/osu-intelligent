"""
Beatmap pool + per-episode map sampler.

Why: training on ONE map for 250k steps (= ~9 episodes of a 4-minute map)
teaches the agent that map, not osu!. A pool of maps, cropped into short
random windows, gives hundreds of varied episodes and lets us measure
generalisation on songs the agent never trained on.
"""
import copy
import math
from pathlib import Path

import gymnasium as gym
import numpy as np

from core.beatmap import load_beatmap
from core.game_state import GameState

META_KEYS = (
    "current_map_audio",
    "current_map_CS",
    "current_map_AR",
    "current_map_OD",
)


def _object_end(obj):
    return obj["end_time"] if obj["type"] == "slider" else obj["time"]


def jump_speed_p95(objects):
    """95th percentile of (distance / time) between consecutive objects, px/s.
    A cheap, honest difficulty number for 'how fast must the cursor move'."""
    speeds = []
    for a, b in zip(objects, objects[1:]):
        ax, ay = (
            (a["end_x"], a["end_y"]) if a["type"] == "slider" else (a["x"], a["y"])
        )
        dt = max(b["time"] - _object_end(a), 1.0)
        speeds.append(math.hypot(b["x"] - ax, b["y"] - ay) / dt * 1000.0)
    if not speeds:
        return 0.0
    speeds.sort()
    return speeds[int(len(speeds) * 0.95)]


def song_name(stem):
    """'Artist - Title [Diff]' -> 'Artist - Title'."""
    return stem.rsplit(" [", 1)[0]


class MapEntry:
    def __init__(self, path, data, meta):
        self.path = Path(path)
        self.name = self.path.stem
        self.song = song_name(self.name)
        self.data = data
        self.meta = meta
        self.speed = jump_speed_p95(data["objects"])

    def __repr__(self):
        return f"{self.name} ({len(self.data['objects'])} obj, p95 {self.speed:.0f}px/s)"


class MapPool:
    """Loads, filters and splits beatmaps into train / eval sets."""

    def __init__(self, train, evaluation):
        self.train = train
        self.eval = evaluation

    @classmethod
    def from_config(cls, maps_cfg, root_dir):
        root = Path(root_dir)
        gs = GameState()

        # 1) Candidate files
        if maps_cfg.get("files"):
            files = [root / f for f in maps_cfg["files"]]
        else:
            folder = root / maps_cfg.get("dir", "osupy/beatmaps")
            files = sorted(folder.glob("*.txt"))

        include = [s.lower() for s in maps_cfg.get("include", [])]
        exclude = [s.lower() for s in maps_cfg.get("exclude", [])]
        max_speed = maps_cfg.get("max_jump_speed")
        min_speed = maps_cfg.get("min_jump_speed")
        min_objects = maps_cfg.get("min_objects", 20)

        entries = []
        for f in files:
            name = f.stem.lower()
            if include and not any(s in name for s in include):
                continue
            if any(s in name for s in exclude):
                continue
            try:
                data = load_beatmap(str(f), gs)
            except (ValueError, OSError) as error:
                print(f"[MapPool] skipped {f.name}: {error}")
                continue
            if len(data["objects"]) < min_objects:
                continue
            meta = {k: getattr(gs, k) for k in META_KEYS}
            entry = MapEntry(f, data, meta)
            if max_speed is not None and entry.speed > max_speed:
                continue
            if min_speed is not None and entry.speed < min_speed:
                continue
            entries.append(entry)

        # 2) Hold out whole SONGS (all difficulties) for evaluation
        eval_songs = [s.lower() for s in maps_cfg.get("eval_songs", [])]
        train, held = [], []
        for e in entries:
            if any(s in e.song.lower() for s in eval_songs):
                held.append(e)
            else:
                train.append(e)

        if not train:
            raise ValueError("MapPool: no training maps match the filters.")
        if eval_songs and not held:
            raise ValueError(
                "MapPool: eval_songs matched nothing after filtering. "
                "Relax the filters or change eval_songs."
            )
        # No held-out songs configured: evaluate on the training maps.
        return cls(train, held or train)

    def summary(self):
        lines = [
            f"train maps: {len(self.train)} "
            f"({len({e.song for e in self.train})} songs)",
            f"eval  maps: {len(self.eval)} "
            f"({len({e.song for e in self.eval})} songs)",
        ]
        return "\n".join(lines)


class MapSamplerWrapper(gym.Wrapper):
    """
    Supplies a map (and optionally a random time window) on every reset().

    mode "random"     : random map, random window  (training)
    mode "sequential" : cycle through maps in order, full map (evaluation)
    episode_seconds   : window length for random mode, 0 = full map
    """

    def __init__(
        self,
        env,
        entries,
        mode="random",
        episode_seconds=30.0,
        lead_in_ms=1000.0,
        seed=None,
    ):
        super().__init__(env)
        if mode not in ("random", "sequential"):
            raise ValueError(f"Unknown sampler mode: {mode}")
        self.entries = entries
        self.mode = mode
        self.episode_seconds = float(episode_seconds)
        self.lead_in_ms = float(lead_in_ms)
        self.rng = np.random.default_rng(seed)
        self._next = 0
        self.current_entry = None

    def _crop(self, objects):
        if self.mode == "sequential" or self.episode_seconds <= 0:
            return objects, 0

        start_index = int(self.rng.integers(0, len(objects)))
        t0 = objects[start_index]["time"]
        t1 = t0 + self.episode_seconds * 1000.0

        window = [o for o in objects[start_index:] if o["time"] <= t1]
        return window, start_index

    def reset(self, *, seed=None, options=None):
        if seed is not None:
            self.rng = np.random.default_rng(seed)

        if self.mode == "sequential":
            entry = self.entries[self._next % len(self.entries)]
            self._next += 1
        else:
            entry = self.entries[int(self.rng.integers(0, len(self.entries)))]
        self.current_entry = entry

        objects, start_index = self._crop(entry.data["objects"])
        objects = copy.deepcopy(objects)

        map_data = dict(entry.data)
        map_data["objects"] = objects

        # Cursor starts where the previous object ended (or at the centre).
        cursor_start = None
        if start_index > 0:
            prev = entry.data["objects"][start_index - 1]
            if prev["type"] == "slider":
                cursor_start = (prev["end_x"], prev["end_y"])
            else:
                cursor_start = (prev["x"], prev["y"])

        start_time = max(0.0, objects[0]["time"] - self.lead_in_ms)

        # Restore the metadata the renderer may read (CS / AR / OD / audio).
        gs = self.env.unwrapped.game.game_state
        for key, value in entry.meta.items():
            setattr(gs, key, value)

        options = dict(options or {})
        options.update(
            map_data=map_data,
            map_name=entry.name,
            start_time=start_time,
        )
        if cursor_start is not None:
            options["cursor_start"] = cursor_start

        return self.env.reset(seed=seed, options=options)


def find_entries(root_dir, name_filter, maps_dir="osupy/beatmaps"):
    """All maps whose filename contains `name_filter` (no difficulty filter,
    no train/eval split). Used by the play / evaluate scripts."""
    pool = MapPool.from_config(
        {
            "dir": maps_dir,
            "include": [name_filter],
            "max_jump_speed": None,
            "eval_songs": [],
        },
        root_dir,
    )
    return pool.train
