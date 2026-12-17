"""
Preview engine used by the studio for the training viewport and the Play screen.

Runs ONE policy on ONE map at a fixed tick rate, renders the osupy game to an
offscreen surface and draws a small overlay (cursor trail, keys).
"""
import os
import sys
import time
from collections import deque
from pathlib import Path

import numpy as np
import pygame

AI_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AI_DIR))

from stable_baselines3 import PPO

from environment.factory import ROOT_DIR, build_env, build_pool  # adds osupy to sys.path
from core.game import Game
from studio import store

OSUPY_DIR = ROOT_DIR / "osupy"
SCALE = 1.5          # osupy: playfield px -> window px
SIZE = (768, 576)


def render_offscreen(game, surface, t):
    """game.render() draws to game.screen and flips the display: point it at
    our own surface and neutralise the flip."""
    game.screen = surface
    flip = pygame.display.flip
    pygame.display.flip = lambda: None
    try:
        game.render(t)
    finally:
        pygame.display.flip = flip


class Preview:
    def __init__(self):
        self.surface = pygame.Surface(SIZE)
        self.games = {}                     # audio on/off -> Game (heavy, reused)
        self.model = None
        self.model_key = None
        self.pools = {}
        self.env = None
        self.obs = None
        self.spec = None
        self.done = True
        self.paused = False
        self.fast = False
        self.audio_on = False
        self.acc = 0.0
        self.trail = deque(maxlen=24)
        self.keys = (False, False)
        self.stats = {}
        self.error = ""

    # ------------------------------------------------------------ loading
    def _game(self, audio):
        if audio not in self.games:
            cwd = os.getcwd()
            os.chdir(OSUPY_DIR)   # osupy loads sounds / music with relative paths
            try:
                self.games[audio] = Game(enable_audio=audio, enable_display=False)
            finally:
                os.chdir(cwd)
        return self.games[audio]

    def pool_for(self, cfg, key):
        if key not in self.pools:
            self.pools[key] = build_pool(cfg)
        return self.pools[key]

    def load_model(self, path):
        path = str(path)
        key = (path, os.path.getmtime(path))
        if key != self.model_key:
            self.model = PPO.load(path, device="cpu")
            self.model_key = key
        return self.model

    def refresh_model(self, path):
        """Hot-reload (training viewport): swap weights if the file changed."""
        try:
            self.load_model(path)
        except Exception:     # file being written
            pass

    # ------------------------------------------------------------ session
    def start(self, run_dir, model_path, spec, assist="full", tick=None,
              audio=False, key_gate=False, fast=False, curve=0.0):
        """assist: full | relax | autopilot (what is automated at playback)."""
        self.stop_audio()
        self.error = ""
        try:
            # a snapshot carries the abilities it was trained with
            cfg = store.run_cfg(run_dir, Path(model_path).with_name("agent.json"))
            cfg["env"]["script_curve"] = float(curve)
            if tick:
                cfg["simulation_rate"] = int(tick)
            mode = cfg["env"]["training_mode"]
            cfg["env"]["key_gate"] = bool(key_gate)
            # A standard model can have either half automated.
            cfg["env"]["auto_click"] = assist == "relax" and mode == "standard"
            cfg["env"]["auto_aim"] = assist == "autopilot" and mode == "standard"

            self.fast = fast
            self.audio_on = bool(audio) and not fast and abs(spec.speed - 1.0) < 1e-6
            game = self._game(self.audio_on)
            pool = self.pool_for(cfg, str(run_dir))
            self.env = build_env(cfg, pool, sequential=[spec], game=game, audio=self.audio_on)
            if self.audio_on:
                self.env.env.lead_in_ms = 1e12      # start at t=0 so music lines up
            self.model = self.load_model(model_path)
            self.obs, _ = self.env.reset()
        except Exception as error:     # surfaced in the UI instead of crashing
            self.error = f"{type(error).__name__}: {error}"
            self.done = True
            return False

        u = self.env.unwrapped
        self.spec, self.done, self.paused, self.acc = spec, False, False, 0.0
        self.trail.clear()
        self.stats = {"combo": 0, "misses": 0, "accuracy": 100.0, "t": 0.0, "events": 0,
                      "tick": u.simulation_rate, "mode": assist, "ended": False}
        if self.audio_on:
            self._start_music(game)
        self.draw_frame()
        return True

    def _start_music(self, game):
        gs = game.game_state
        cwd = os.getcwd()
        os.chdir(OSUPY_DIR)
        try:
            if game.audio.load_music(gs.current_map_audio, self.spec.speed):
                game.audio.play_music()
            else:
                self.audio_on = False
        finally:
            os.chdir(cwd)

    def stop_audio(self):
        if self.audio_on and self.games.get(True):
            try:
                self.games[True].audio.stop_music()
            except Exception:
                pass

    def toggle_pause(self):
        self.paused = not self.paused
        if self.audio_on:
            if self.paused:
                pygame.mixer.music.pause()
            else:
                pygame.mixer.music.unpause()

    # ------------------------------------------------------------ stepping
    def _step(self):
        action, _ = self.model.predict(self.obs, deterministic=True)
        self.obs, _, term, trunc, info = self.env.step(action)
        u = self.env.unwrapped
        self.trail.append((float(u.cursor[0]), float(u.cursor[1])))
        held = u.game.held_inputs
        self.keys = (bool(held["z"]), bool(held["x"]))
        state = u.game.game_state
        self.stats.update(combo=state.combo, misses=state.misses,
                          accuracy=float(state.accuracy), t=u.current_time)
        if term or trunc:
            self.done = True
            self.stats["ended"] = True
            self.stats.update({k: info[k] for k in ("count_300", "count_100", "count_50", "max_combo") if k in info})
            self.stop_audio()

    def update(self, dt_ms):
        if self.done or self.paused or self.env is None:
            return
        u = self.env.unwrapped
        if self.fast:
            end = time.perf_counter() + 0.012
            while not self.done and time.perf_counter() < end:
                self._step()
        else:
            if self.audio_on and pygame.mixer.music.get_busy():
                target = pygame.mixer.music.get_pos()
                n = 0
                while not self.done and u.current_time < target and n < 30:
                    self._step(); n += 1
            else:
                self.acc += dt_ms
                n = 0
                while not self.done and self.acc >= u.simulation_dt and n < 30:
                    self._step(); self.acc -= u.simulation_dt; n += 1
                self.acc = min(self.acc, 100.0)
        self.draw_frame()

    # ------------------------------------------------------------ drawing
    def draw_frame(self):
        if self.env is None:
            return
        u = self.env.unwrapped
        render_offscreen(u.game, self.surface, u.current_time)
