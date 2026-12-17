"""
Beatmap pool + per-episode sampler that MIRRORS osupy's autoplay mode.

Autoplay picks maps filtered by object count / OD, then rolls a random speed,
a random EZ / NM / HR and HD, and finally keeps the map only if its
*final* star rating is inside [min_difficulty, max_difficulty].
Training does exactly the same thing on every episode, so the agent is
trained on the distribution it will be shown in the GUI.

Two sources (maps.source):
    "autoplay" : sample like above (config keys = osupy autoplay_config)
    "playlist" : sample from an osupy playlist JSON (fixed per-map mods)
"""
import copy
import json
from dataclasses import dataclass
from pathlib import Path

import gymnasium as gym
import numpy as np

from core.beatmap import (
    get_beatmap_length,
    get_beatmap_od,
    get_difficulty,
    load_beatmap,
)
from core.game_state import GameState

DIFFICULTY_MODS = {"ez": -1, "nm": 0, "hr": 1}

META_KEYS = (
    "current_map_audio",
    "current_map_CS",
    "current_map_AR",
    "current_map_OD",
)

# Same keys / meaning as GameState.autoplay_config in osupy.
AUTOPLAY_DEFAULTS = {
    "min_length": 1,
    "max_length": 999999,
    "min_od": 0,
    "max_od": 999,
    "min_difficulty": 0,
    "max_difficulty": 999,
    "min_speed": 1.0,
    "max_speed": 1.0,
    "allow_ez": True,
    "allow_nm": True,
    "allow_hr": True,
    "allow_hd": True,
}


def song_name(stem):
    """'Artist - Title [Diff]' -> 'Artist - Title'."""
    return stem.rsplit(" [", 1)[0]


@dataclass
class MapFile:
    path: Path
    length: int      # object count (osupy's "length")
    od: float

    @property
    def name(self):
        return self.path.stem

    @property
    def song(self):
        return song_name(self.name)


@dataclass
class MapSpec:
    """One concrete episode source: a file + the mods it is played with."""
    file: MapFile
    speed: float = 1.0
    mod: str = "nm"          # ez | nm | hr
    hidden: int = 0
    stars: float = 0.0

    @property
    def name(self):
        return self.file.name

    def label(self):
        mods = self.mod.upper() + ("+HD" if self.hidden else "")
        return f"{self.name} | {mods} | {self.speed:.2f}x | {self.stars:.2f}*"


def make_spec(map_file, speed=1.0, mod="nm", hidden=0):
    stars = get_difficulty(
        map_file.path, speed, DIFFICULTY_MODS[mod], hidden
    )
    return MapSpec(map_file, float(speed), mod, int(hidden), stars)


def load_spec(spec, scratch=None):
    """Load a spec with its speed / difficulty mods applied.
    Returns (map_data, meta) where meta = CS/AR/OD/audio for the renderer."""
    gs = scratch or GameState()
    gs.settings["speed_modifier"] = spec.speed
    gs.settings["difficulty_modifier"] = DIFFICULTY_MODS[spec.mod]
    gs.settings["hidden_modifier"] = spec.hidden
    data = load_beatmap(str(spec.file.path), gs)
    meta = {k: getattr(gs, k) for k in META_KEYS}
    return data, meta


def scan_map_files(folder, files=None, include=(), exclude=()):
    paths = [Path(f) for f in files] if files else sorted(Path(folder).glob("*.txt"))
    include = [s.lower() for s in include]
    exclude = [s.lower() for s in exclude]

    out = []
    for p in paths:
        name = p.stem.lower()
        if include and not any(s in name for s in include):
            continue
        if any(s in name for s in exclude):
            continue
        try:
            out.append(MapFile(p, get_beatmap_length(p), get_beatmap_od(p)))
        except (OSError, ValueError, TypeError) as error:
            print(f"[MapPool] skipped {p.name}: {error}")
    return out


class MapPool:
    """Training sampler + fixed held-out evaluation list."""

    def __init__(self, train_files, eval_files, autoplay, playlist_specs, eval_mods):
        self.train_files = train_files
        self.eval_files = eval_files
        self.autoplay = autoplay
        self.playlist_specs = playlist_specs      # None unless source=playlist
        self.eval_mods = eval_mods
        self.fallbacks = 0          # draws that had to use the closest map

        self._eligible = [
            f for f in train_files
            if autoplay["min_length"] <= f.length <= autoplay["max_length"]
            and autoplay["min_od"] <= (f.od if f.od is not None else 0) <= autoplay["max_od"]
        ]

    def update_autoplay(self, changes):
        """Live edit of the autoplay-style filters (studio)."""
        self.autoplay.update(changes)
        a = self.autoplay
        self._eligible = [
            f for f in self.train_files
            if a["min_length"] <= f.length <= a["max_length"]
            and a["min_od"] <= (f.od if f.od is not None else 0) <= a["max_od"]
        ] or self._eligible

    # ---------------- construction ----------------

    @classmethod
    def from_config(cls, maps_cfg, root_dir):
        root = Path(root_dir)
        folder = root / maps_cfg.get("dir", "osupy/beatmaps")

        files = scan_map_files(
            folder,
            [root / f for f in maps_cfg.get("files", [])] or None,
            maps_cfg.get("include", []),
            maps_cfg.get("exclude", []),
        )

        eval_songs = [s.lower() for s in maps_cfg.get("eval_songs", [])]
        held = [f for f in files if any(s in f.song.lower() for s in eval_songs)]
        train = [f for f in files if f not in held]

        autoplay = {**AUTOPLAY_DEFAULTS, **maps_cfg.get("autoplay", {})}
        eval_mods = maps_cfg.get("eval_mods", [{"speed": 1.0, "mod": "nm"}])

        playlist_specs = None
        if maps_cfg.get("source", "autoplay") == "playlist":
            playlist_specs = cls._load_playlist(maps_cfg["playlist"], root, folder, held)

        if not train and playlist_specs is None:
            raise ValueError("MapPool: no training maps match the filters.")

        pool = cls(train, held or train, autoplay, playlist_specs, eval_mods)

        if playlist_specs is None and not pool._eligible:
            raise ValueError(
                "MapPool: no map passes min/max length and OD in 'autoplay'."
            )
        if eval_songs and not held:
            raise ValueError("MapPool: eval_songs matched no map file.")
        if maps_cfg.get("check_eval", True) and not pool.eval_specs():
            raise ValueError(
                "MapPool: no evaluation map falls inside the star range. "
                "Widen min/max_difficulty or change eval_songs."
            )
        return pool

    @staticmethod
    def _load_playlist(name, root, folder, held):
        path = Path(name)
        if not path.is_file():
            path = root / "osupy" / "config" / "playlists" / (
                name if name.endswith(".json") else f"{name}.json"
            )
        with open(path, "r", encoding="utf-8") as f:
            entries = json.load(f).get("maps", [])

        held_paths = {h.path.name for h in held}
        specs = []
        for e in entries:
            p = Path(e["file"])
            p = p if p.is_absolute() else folder / p
            if p.name in held_paths:
                continue
            mod = {-1: "ez", 0: "nm", 1: "hr"}[int(e.get("difficulty_modifier", 0))]
            mf = MapFile(p, get_beatmap_length(p), get_beatmap_od(p))
            specs.append(make_spec(mf, e.get("speed_modifier", 1.0), mod,
                                   e.get("hidden_modifier", 0)))
        if not specs:
            raise ValueError(f"MapPool: playlist '{name}' has no usable map.")
        return specs

    # ---------------- sampling ----------------

    def sample_train(self, rng):
        if self.playlist_specs is not None:
            return self.playlist_specs[int(rng.integers(len(self.playlist_specs)))]

        cfg = self.autoplay
        mods = [m for m in ("ez", "nm", "hr") if cfg[f"allow_{m}"]]
        if not mods:
            raise ValueError("MapPool: all of allow_ez/nm/hr are false.")

        # Same roll as osupy's start_autoplay_map(), rejection-sampled on the
        # FINAL star rating (speed + mods applied). If nothing lands inside the
        # range, use the closest map instead of crashing the trainer.
        best = None
        for _ in range(300):
            mf = self._eligible[int(rng.integers(len(self._eligible)))]
            speed = float(rng.uniform(min(cfg["min_speed"], cfg["max_speed"]),
                                      max(cfg["min_speed"], cfg["max_speed"])))
            mod = mods[int(rng.integers(len(mods)))]
            hidden = int(cfg["allow_hd"] and rng.random() < 0.5)
            stars = get_difficulty(mf.path, speed, DIFFICULTY_MODS[mod], hidden)
            if cfg["min_difficulty"] <= stars <= cfg["max_difficulty"]:
                return MapSpec(mf, speed, mod, hidden, stars)
            miss = max(cfg["min_difficulty"] - stars, stars - cfg["max_difficulty"])
            if best is None or miss < best[0]:
                best = (miss, MapSpec(mf, speed, mod, hidden, stars))

        self.fallbacks += 1
        return best[1]

    def feasible(self, changes=None, tries=80, seed=0):
        """Does any map land inside the star range (with `changes` applied)?"""
        cfg = {**self.autoplay, **(changes or {})}
        mods = [m for m in ("ez", "nm", "hr") if cfg[f"allow_{m}"]]
        if not mods or cfg["min_difficulty"] > cfg["max_difficulty"]:
            return False
        rng = np.random.default_rng(seed)
        for _ in range(tries):
            mf = self._eligible[int(rng.integers(len(self._eligible)))]
            speed = float(rng.uniform(min(cfg["min_speed"], cfg["max_speed"]),
                                      max(cfg["min_speed"], cfg["max_speed"])))
            mod = mods[int(rng.integers(len(mods)))]
            if cfg["min_difficulty"] <= get_difficulty(mf.path, speed, DIFFICULTY_MODS[mod], 0) <= cfg["max_difficulty"]:
                return True
        return False

    def eval_specs(self):
        """Held-out songs x eval_mods, kept when inside the star range."""
        cfg = self.autoplay
        specs = []
        for mf in self.eval_files:
            for m in self.eval_mods:
                s = make_spec(mf, m.get("speed", 1.0), m.get("mod", "nm"),
                              m.get("hidden", 0))
                if cfg["min_difficulty"] <= s.stars <= cfg["max_difficulty"]:
                    specs.append(s)
        return specs

    def summary(self):
        songs = len({f.song for f in self.train_files})
        eval_n = len(self.eval_specs())
        eval_songs = len({s.file.song for s in self.eval_specs()})
        source = "playlist" if self.playlist_specs else "autoplay-style"
        return (
            f"train: {len(self._eligible) if not self.playlist_specs else len(self.playlist_specs)} "
            f"maps ({songs} songs), {source} sampling, "
            f"{self.autoplay['min_difficulty']}-{self.autoplay['max_difficulty']}*, "
            f"{self.autoplay['min_speed']}-{self.autoplay['max_speed']}x\n"
            f"eval : {eval_n} episodes ({eval_songs} held-out songs)"
        )


class MapSamplerWrapper(gym.Wrapper):
    """
    Supplies a map (+mods, + optional random window) on every reset().

    mode "random"     : pool.sample_train() each episode, random window
    mode "sequential" : cycle through `specs` in order, full map
    """

    def __init__(
        self,
        env,
        pool=None,
        specs=None,
        mode="random",
        episode_seconds=30.0,
        lead_in_ms=1000.0,
        seed=None,
    ):
        super().__init__(env)
        if mode not in ("random", "sequential"):
            raise ValueError(f"Unknown sampler mode: {mode}")
        if mode == "random" and pool is None:
            raise ValueError("random mode needs a pool")
        if mode == "sequential" and not specs:
            raise ValueError("sequential mode needs specs")

        self.pool = pool
        self.specs = specs
        self.mode = mode
        self.episode_seconds = float(episode_seconds)
        self.lead_in_ms = float(lead_in_ms)
        self.rng = np.random.default_rng(seed)
        self._next = 0
        self._scratch = GameState()
        self.current_spec = None

    def set_autoplay(self, changes):
        self.pool.update_autoplay(changes)
        return True

    def set_episode_seconds(self, seconds):
        self.episode_seconds = float(seconds)
        return True

    def _crop(self, objects):
        if self.mode == "sequential" or self.episode_seconds <= 0:
            return objects, 0

        start_index = int(self.rng.integers(0, len(objects)))
        t1 = objects[start_index]["time"] + self.episode_seconds * 1000.0
        window = [o for o in objects[start_index:] if o["time"] <= t1]
        return window, start_index

    def reset(self, *, seed=None, options=None):
        if seed is not None:
            self.rng = np.random.default_rng(seed)

        if self.mode == "sequential":
            spec = self.specs[self._next % len(self.specs)]
            self._next += 1
        else:
            spec = self.pool.sample_train(self.rng)
        self.current_spec = spec

        data, meta = load_spec(spec, self._scratch)
        objects, start_index = self._crop(data["objects"])

        map_data = dict(data)
        map_data["objects"] = copy.deepcopy(objects)

        cursor_start = None
        if start_index > 0:
            prev = data["objects"][start_index - 1]
            if prev["type"] == "slider":
                cursor_start = (prev["end_x"], prev["end_y"])
            else:
                cursor_start = (prev["x"], prev["y"])

        start_time = max(0.0, map_data["objects"][0]["time"] - self.lead_in_ms)

        # Keep the game's own settings / renderer metadata in sync.
        gs = self.env.unwrapped.game.game_state
        gs.settings["speed_modifier"] = spec.speed
        gs.settings["difficulty_modifier"] = DIFFICULTY_MODS[spec.mod]
        gs.settings["hidden_modifier"] = spec.hidden
        for key, value in meta.items():
            setattr(gs, key, value)
        gs.current_map_difficulty = spec.stars

        options = dict(options or {})
        options.update(
            map_data=map_data,
            map_name=spec.name,
            start_time=start_time,
        )
        if cursor_start is not None:
            options["cursor_start"] = cursor_start

        return self.env.reset(seed=seed, options=options)


def find_specs(root_dir, name_filter, speed=1.0, mod="nm", hidden=0,
               maps_dir="osupy/beatmaps"):
    """All maps whose filename contains `name_filter`, with the given mods.
    Used by the play / evaluate scripts."""
    files = scan_map_files(Path(root_dir) / maps_dir, include=[name_filter])
    return [make_spec(f, speed, mod, hidden) for f in files]
