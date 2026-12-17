# ai/environment/osupy_env.py
import math
import sys
from pathlib import Path

import numpy as np
import pygame

from environment.base_env import BaseGameEnv

# Find osu-intelligent/ and make osupy/ importable
ROOT_DIR = Path(__file__).resolve().parents[2]
OSUPY_DIR = ROOT_DIR / "osupy"
sys.path.insert(0, str(OSUPY_DIR))

from core.timing import slider_position

PLAY_W = 512.0
PLAY_H = 384.0


class OsuPyEnv(BaseGameEnv):
    """
    Gymnasium environment for training an AI to play OsuPy.

    training_mode  (what the AGENT controls; sets the action layout)
        "relax"    : keys are pressed automatically at the right time
                     (circles AND sliders). The agent only controls the cursor.
                     action = [x, y]
        "autopilot": the cursor follows the notes automatically. The agent
                     only controls the keys.  action = [key_z, key_x]
        "standard" : the agent controls everything.
                     action = [x, y, key_z, key_x]

    auto_aim / auto_click  (playback assists, any training_mode)
        Override one half of the agent with the scripted version. A
        "standard" model played with auto_click behaves like relax, with
        auto_aim like autopilot. The action layout does not change.

    action_mode
        "delta"    : action[0:2] = desired cursor velocity in [-1, 1]
                     (1.0 = max_cursor_speed). Movement is limited by
                     max_acceleration, so the cursor is smooth by construction.
                     This is MUCH easier to learn than absolute positions.
        "absolute" : action[0:2] = cursor position in [-1, 1] -> playfield.
                     (legacy behaviour, kept for the old test scripts)
    """

    def __init__(
        self,
        game,
        adapter,
        simulation_rate=60,
        max_episode_steps=100000,
        render_mode=None,
        render_interval=1,
        training_mode="standard",
        action_mode="absolute",
        max_cursor_speed=2500.0,
        max_acceleration=30000.0,
        key_gate=False,
        no_retreat=False,
        auto_aim=False,
        auto_click=False,
        limit_kps=0.0,
        script_curve=0.0,
    ):
        if training_mode not in ("standard", "relax", "autopilot"):
            raise ValueError(f"Unsupported training mode: {training_mode}")
        if action_mode not in ("absolute", "delta"):
            raise ValueError(f"Unsupported action mode: {action_mode}")

        super().__init__(
            adapter=adapter,
            max_episode_steps=max_episode_steps,
            action_dim=4 if training_mode == "standard" else 2,
        )

        if simulation_rate <= 0:
            raise ValueError("simulation_rate must be positive")
        if max_episode_steps < 1:
            raise ValueError("max_episode_steps must be at least 1")
        if render_mode not in (None, "realtime", "fast"):
            raise ValueError(f"Unsupported render mode: {render_mode}")
        if render_interval < 1:
            raise ValueError("render_interval must be at least 1")

        self.game = game
        self.render_mode = render_mode
        self.render_interval = render_interval
        self.training_mode = training_mode
        self.action_mode = action_mode
        self.action_dim = 4 if training_mode == "standard" else 2
        self.auto_aim = auto_aim
        self.auto_click = auto_click
        # Abilities. limit_kps: max key presses per second for the AGENT's
        # keys (0 = unlimited). script_curve: degrees of arc for the scripted
        # autopilot cursor (+ = bows to the right, 0 = straight).
        self.limit_kps = float(limit_kps or 0.0)
        self.script_curve = float(script_curve or 0.0)

        # Optional input filters (no retraining needed):
        #   key_gate   : keys are ignored unless an object is due or a slider
        #                is running (no ghost clicks, no idle holding)
        #   no_retreat : outside sliders, the cursor may not move AWAY from
        #                the next object (removes idle drift / corner trips)
        self.key_gate = key_gate
        self.no_retreat = no_retreat

        # Cursor kinematics (playfield pixels / second).
        self.max_cursor_speed = float(max_cursor_speed)
        # None or 0 disables the acceleration limit.
        self.max_acceleration = (
            float(max_acceleration) if max_acceleration else None
        )

        if self.render_mode is not None:
            self.game.enable_display()

        # Fixed simulation timestep.
        self.simulation_rate = simulation_rate
        self.simulation_dt = 1000.0 / simulation_rate
        self.current_time = 0.0

        self.render_clock = pygame.time.Clock()
        self.step_count = 0

        self._reset_runtime_state()

    # ============================================================
    # INTERNAL STATE
    # ============================================================

    def set_abilities(self, changes):
        """Live edit from the studio: max_cursor_speed, max_acceleration,
        limit_kps. (The adapter keeps its own velocity scale, so the policy's
        observation does not change when the cap changes.)"""
        if "max_cursor_speed" in changes:
            self.max_cursor_speed = float(changes["max_cursor_speed"])
        if "max_acceleration" in changes:
            self.max_acceleration = float(changes["max_acceleration"]) or None
        if "limit_kps" in changes:
            self.limit_kps = float(changes["limit_kps"] or 0.0)
        return True

    def _reset_runtime_state(self):
        self.cursor = np.array([PLAY_W / 2, PLAY_H / 2], dtype=np.float64)
        self.velocity = np.zeros(2, dtype=np.float64)  # px / s
        self._ptr = 0                      # first unresolved object index
        self._relax_until = {"z": None, "x": None}
        self._relax_prev = {"z": False, "x": False}
        self._relax_done = set()           # object indices already pressed
        self._cmd_keys = (False, False)    # keys the agent asked for (pre-gate)
        self._ap_i = 0                     # scripted-aim object index
        self._last_tap = -1e9              # time of the last agent key press
        self._ap_start = self.cursor.copy()

    # ============================================================
    # RESET
    # ============================================================

    def _reset_game(self, seed=None, options=None):
        options = options or {}

        self._reset_runtime_state()

        self.current_time = float(options.get("start_time", 0.0))
        self.step_count = 0

        map_data = options["map_data"]
        map_name = options.get("map_name", "Training Map")

        self.game.reset_game(map_data, map_name)
        self.game.game_state.settings["human_input"] = False

        # Start gameplay without the normal music/countdown system.
        self.game.game_state.state = "playing"
        self.game.game_state.music_started = True

        start = options.get("cursor_start")
        if start is not None:
            self.cursor[:] = start

        self._ap_start = self.cursor.copy()
        self.game.aim(self.cursor[0], self.cursor[1])

        return self._build_context(), {}

    # ============================================================
    # CONTEXT (what the adapter sees)
    # ============================================================

    def _build_context(self):
        state = self.game.game_state
        objects = state.objects
        t = self.current_time

        while self._ptr < len(objects) and (
            objects[self._ptr]["hit"] or objects[self._ptr]["miss"]
        ):
            self._ptr += 1

        upcoming = []
        active = None
        limit = self.adapter.max_upcoming

        for obj in objects[self._ptr:]:
            if obj["hit"] or obj["miss"]:
                continue

            # A slider whose head was hit: handled as the "active slider".
            if obj["type"] == "slider" and obj.get("started", False):
                if active is None:
                    active = obj
                continue

            upcoming.append(obj)
            if len(upcoming) >= limit:
                break

        ball = ball_future = None
        if active is not None:
            ball = slider_position(active, t)
            ball_future = slider_position(active, t + 100.0)

        return {
            "time": t,
            "cursor": (float(self.cursor[0]), float(self.cursor[1])),
            "cursor_velocity": (
                float(self.velocity[0]),
                float(self.velocity[1]),
            ),
            # With key_gate the policy keeps seeing the keys it COMMANDED, so
            # its input state matches what it saw during training.
            "held": self._cmd_keys if self.key_gate else (
                bool(self.game.held_inputs["z"]),
                bool(self.game.held_inputs["x"]),
            ),
            "upcoming_objects": upcoming,
            "active_slider": active,
            "slider_ball": ball,
            "slider_ball_future": ball_future,
            "combo": state.combo,
            "accuracy": state.accuracy,
            "misses": state.misses,
        }

    # ============================================================
    # RELAX
    # ============================================================

    def _get_relax_input(self):
        """
        Automatic key presses.

        - Circle  : press for one step at its time.
        - Slider  : press at its head time, HOLD until the slider ends.
        - Two keys are alternated so a new press is always a rising edge,
          even while a slider is being held.
        """
        t = self.current_time
        half = self.simulation_dt / 2.0

        # Release keys whose hold time is over.
        for key in ("z", "x"):
            until = self._relax_until[key]
            if until is not None and t >= until:
                self._relax_until[key] = None

        objects = self.game.game_state.objects

        for index in range(self._ptr, len(objects)):
            obj = objects[index]

            if obj["time"] - half > t:
                break  # sorted by time: nothing else is due yet

            if obj["hit"] or obj["miss"] or obj.get("started", False):
                continue
            if index in self._relax_done:
                continue
            if not (obj["time"] - half <= t < obj["time"] + half):
                continue

            # A key can only produce a rising edge if it was released
            # during the previous step.
            for key in ("z", "x"):
                if (
                    self._relax_until[key] is None
                    and not self._relax_prev[key]
                ):
                    if obj["type"] == "slider":
                        # +dt so the key is still down on the step where
                        # the game evaluates the slider end.
                        self._relax_until[key] = (
                            obj["end_time"] + self.simulation_dt
                        )
                    else:
                        self._relax_until[key] = t + self.simulation_dt
                    self._relax_done.add(index)
                    break

        keys = {k: self._relax_until[k] is not None for k in ("z", "x")}
        self._relax_prev = dict(keys)
        return keys["z"], keys["x"]

    # ============================================================
    # WHO CONTROLS WHAT
    # ============================================================

    @property
    def agent_controls_aim(self):
        return self.training_mode in ("relax", "standard") and not self.auto_aim

    @property
    def agent_controls_keys(self):
        return self.training_mode in ("standard", "autopilot") and not self.auto_click

    # ============================================================
    # SCRIPTED AIM (autopilot)
    # ============================================================

    @staticmethod
    def _obj_end(obj):
        return obj["end_time"] if obj["type"] == "slider" else obj["time"]

    @staticmethod
    def _obj_end_pos(obj):
        if obj["type"] == "slider":
            return np.array([obj["end_x"], obj["end_y"]], dtype=np.float64)
        return np.array([obj["x"], obj["y"]], dtype=np.float64)

    def _scripted_position(self, t):
        """Smooth path through the notes: glide from the end of the previous
        object to the next one, arriving exactly at its time; ride the ball
        on sliders."""
        objects = self.game.game_state.objects

        while self._ap_i < len(objects) and self._obj_end(objects[self._ap_i]) <= t:
            self._ap_i += 1
        if self._ap_i >= len(objects):
            return self._obj_end_pos(objects[-1])

        obj = objects[self._ap_i]
        if obj["type"] == "slider" and t >= obj["time"]:
            return np.array(slider_position(obj, t), dtype=np.float64)

        if self._ap_i == 0:
            origin, t0 = self._ap_start, max(obj["time"] - 700.0, 0.0)
        else:
            prev = objects[self._ap_i - 1]
            origin, t0 = self._obj_end_pos(prev), self._obj_end(prev)

        span = max(obj["time"] - t0, 1.0)
        s = min(max((t - t0) / span, 0.0), 1.0)
        s = s * s * (3.0 - 2.0 * s)  # smoothstep
        target = np.array([obj["x"], obj["y"]], dtype=np.float64)
        pos = origin + (target - origin) * s

        # Optional arc in slow sections (gap > 350 ms): sagitta of a circular arc
        # that leaves the chord at `script_curve` degrees.
        if self.script_curve and span > 350.0:
            chord = target - origin
            length = float(np.hypot(*chord))
            if length > 1.0:
                bulge = 0.5 * length * math.tan(math.radians(abs(self.script_curve)) / 2.0)
                right = np.array([-chord[1], chord[0]]) / length   # screen coords (y down)
                sign = 1.0 if self.script_curve > 0 else -1.0
                pos = pos + sign * bulge * math.sin(math.pi * s) * right
        return pos

    def _scripted_cursor(self):
        dt = self.simulation_dt / 1000.0
        new_pos = self._scripted_position(self.current_time)
        self.velocity = (new_pos - self.cursor) / dt
        self.cursor = new_pos

    # ============================================================
    # OPTIONAL INPUT FILTERS
    # ============================================================

    def _gate_keys(self, key_z, key_x):
        t = self.current_time
        window = self.game.game_state.hit_window[0]  # 300 (great) window
        objects = self.game.game_state.objects

        due = sliding = False
        for obj in objects[self._ptr:]:
            if obj["time"] - window > t:
                break
            if obj["hit"] or obj["miss"]:
                continue
            if obj["type"] == "slider" and obj.get("started", False):
                sliding = True
            elif abs(obj["time"] - t) <= window:
                due = True

        if due:
            return key_z, key_x
        if sliding:  # keep holding, but no new presses
            held = self.game.held_inputs
            return key_z and held["z"], key_x and held["x"]
        return False, False

    def _limit_taps(self, key_z, key_x):
        """A new press is ignored if it comes sooner than 1/limit_kps after
        the previous one (holding is unaffected)."""
        gap = 1000.0 / self.limit_kps
        held = self.game.held_inputs
        out = []
        for key, name in ((key_z, "z"), (key_x, "x")):
            rising = key and not held[name]
            if rising:
                if self.current_time - self._last_tap < gap:
                    key = False
                else:
                    self._last_tap = self.current_time
            out.append(key)
        return out[0], out[1]

    def _remove_retreat(self, action):
        objects = self.game.game_state.objects
        target = None
        for obj in objects[self._ptr:]:
            if obj["hit"] or obj["miss"]:
                continue
            if obj["type"] == "slider" and obj.get("started", False):
                return action  # following a slider: no filtering
            target = obj
            break
        if target is None:
            return action

        to_target = np.array([target["x"], target["y"]]) - self.cursor
        dist = np.linalg.norm(to_target)

        # Only filter while the note is still far away in time AND space.
        # Close to the note the agent must be free to brake / correct.
        if dist < 150.0 or target["time"] - self.current_time < 250.0:
            return action

        direction = to_target / dist
        move = np.array(action[:2], dtype=np.float64)
        along = float(move @ direction)
        if along < 0.0:  # moving away: keep only the sideways part
            move = move - along * direction
        action = np.array(action, dtype=np.float32)
        action[:2] = np.clip(move, -1.0, 1.0)
        return action

    # ============================================================
    # CURSOR
    # ============================================================

    def _move_cursor(self, action):
        if self.action_mode == "absolute":
            self.cursor[0] = (float(action[0]) + 1.0) * 0.5 * PLAY_W
            self.cursor[1] = (float(action[1]) + 1.0) * 0.5 * PLAY_H
            return

        dt = self.simulation_dt / 1000.0
        desired = np.array(action[:2], dtype=np.float64) * self.max_cursor_speed

        # Limit total speed to max_cursor_speed.
        speed = np.linalg.norm(desired)
        if speed > self.max_cursor_speed:
            desired *= self.max_cursor_speed / speed

        if self.max_acceleration is not None:
            dv = desired - self.velocity
            dv_norm = np.linalg.norm(dv)
            dv_max = self.max_acceleration * dt
            if dv_norm > dv_max:
                dv *= dv_max / dv_norm
            self.velocity = self.velocity + dv
        else:
            self.velocity = desired

        new_pos = self.cursor + self.velocity * dt

        # Stay inside the playfield; kill velocity against the walls.
        for axis, limit in enumerate((PLAY_W, PLAY_H)):
            if new_pos[axis] < 0.0 or new_pos[axis] > limit:
                new_pos[axis] = min(max(new_pos[axis], 0.0), limit)
                self.velocity[axis] = 0.0

        self.cursor = new_pos

    # ============================================================
    # STEP
    # ============================================================

    def _step_game(self, action):
        if self.render_mode == "realtime":
            self.render_clock.tick(self.simulation_rate)

        action = np.asarray(action, dtype=np.float32)[: self.action_dim]
        mode = self.training_mode

        # ---- cursor ----
        if mode == "autopilot" or self.auto_aim:
            self._scripted_cursor()
        else:
            if self.no_retreat and self.action_mode == "delta":
                action = self._remove_retreat(action)
            self._move_cursor(action)

        # ---- keys ----
        if mode == "relax" or self.auto_click:
            key_z, key_x = self._get_relax_input()
        else:
            offset = 2 if mode == "standard" else 0
            key_z = bool(action[offset] > 0.0)
            key_x = bool(action[offset + 1] > 0.0)
            self._cmd_keys = (key_z, key_x)
            if self.key_gate:
                key_z, key_x = self._gate_keys(key_z, key_x)
            if self.limit_kps > 0:
                key_z, key_x = self._limit_taps(key_z, key_x)

        self.game.set_ai_input(
            x=self.cursor[0],
            y=self.cursor[1],
            key_z=key_z,
            key_x=key_x,
            current_time=self.current_time,
        )

        self.game.update(self.current_time, simulation_only=True)
        self.current_time += self.simulation_dt
        self.step_count += 1

        context = self._build_context()

        reward = 0.0
        terminated = self.game.is_map_finished(self.current_time)

        # Handle window events every step, even when skipping renders
        if self.render_mode is not None:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.game.running = False

            if self.step_count % self.render_interval == 0:
                self.game.render(self.current_time)

        return context, reward, terminated, {}

    # ============================================================
    # RENDER
    # ============================================================

    def render(self):
        if self.render_mode is None:
            return
        self.game.render(self.current_time)
