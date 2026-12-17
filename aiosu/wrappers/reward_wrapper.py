import math

import gymnasium as gym
import numpy as np

from core.timing import slider_position
from analysis.movement_analyzer import MovementAnalyzer

# Keys copied to the top level of `info` when an episode ends. VecMonitor
# stores them in monitor.csv and TensorBoard logging reads them.
EPISODE_INFO_KEYS = (
    "accuracy", "misses", "max_combo", "completion", "ghost_per_object",
)


class RewardWrapper(gym.Wrapper):
    """
    Turns gameplay events + cursor movement into training rewards.

    Per step it combines:
      * event rewards     (hit / miss / slider end)       -> RewardManager
      * aim progress      (moving toward the next target) -> "aim_precision"
      * slider follow     (is the cursor on the ball now) -> "slider_follow"

    The two per-step terms are what make early training possible: hits
    alone are far too rare for a randomly moving cursor.
    """

    def __init__(self, env, reward_manager, game, max_cursor_speed=2500.0):
        super().__init__(env)

        self.reward_manager = reward_manager
        self.game = game

        self.aim_scale = reward_manager.scale("aim_progress_scale", 0.05)
        self.follow_scale = reward_manager.scale("slider_follow_scale", 0.02)
        # Penalty for a key press that cannot hit anything ("ghost click").
        self.ghost_penalty = reward_manager.scale("ghost_click_penalty", 0.05)
        # Penalty per step for holding a key with nothing to hold it for
        # (no object due, no running slider). Without it the agent learns to
        # keep keys down permanently to avoid the ghost-press penalty.
        self.idle_hold_penalty = reward_manager.scale("idle_hold_penalty", 0.0)
        self._read_curve()

        self.movement_analyzer = MovementAnalyzer(
            max_cursor_speed=max_cursor_speed
        )

        self._objects_total = 0
        self._ghosts = 0
        self._bsum = {}

    # ----------------------------------------------------------

    def reset(self, *, seed=None, options=None):
        self.reward_manager.reset()
        self.movement_analyzer.reset()

        obs, info = self.env.reset(seed=seed, options=options)

        self.game.get_events()  # drop anything emitted during reset
        self._objects_total = len(self.game.game_state.objects)
        self._ghosts = 0
        self._bsum = {}

        return obs, info

    # ----------------------------------------------------------

    def _read_curve(self):
        rm = self.reward_manager
        self.curve_angle = rm.scale("curve_angle", 0.0)       # degrees, + = bow to the right
        self.curve_range = rm.scale("curve_range", 20.0)      # +- tolerance, degrees
        self.curve_weight = rm.scale("curve_weight", 0.0)     # 0 = off

    def _curve_score(self, env, target, target_id, current_time):
        """
        Style reward for SLOW sections only: the angle between the cursor's
        velocity and the straight line to the next note. A constant offset
        draws a smooth spiral that still lands on the note. Skipped when the
        gap since the previous note is < 350 ms (streams / flow aim), during
        sliders and for the last 60 px of the approach.
        Returns a score in [-1, 1] or None when not applicable.
        """
        objects = self.game.game_state.objects
        obj = objects[target_id]
        if target_id > 0:
            prev = objects[target_id - 1]
            prev_end = prev["end_time"] if prev["type"] == "slider" else prev["time"]
            gap = obj["time"] - prev_end
        else:
            gap = obj["time"] - current_time
        if gap < 350.0:
            return None
        line = np.array(target) - env.cursor
        dist = float(np.hypot(*line))
        speed = float(np.hypot(*env.velocity))
        if dist < 60.0 or speed < 300.0:
            return None
        cross = line[0] * env.velocity[1] - line[1] * env.velocity[0]
        dot = float(line @ env.velocity)
        theta = math.degrees(math.atan2(cross, dot))          # + = right of the line
        excess = max(abs(theta - self.curve_angle) - self.curve_range, 0.0)
        return 1.0 - 2.0 * min(excess / 45.0, 1.0)

    def set_reward_params(self, params):
        """Live edit from the studio. Keys are dotted paths inside the reward
        JSON, e.g. "ghost_click_penalty" or "objectives.hit_quality.weight"."""
        rm = self.reward_manager
        for dotted, value in params.items():
            node = rm.config
            *parents, leaf = dotted.split(".")
            for part in parents:
                node = node[part]
            node[leaf] = value
        self.aim_scale = rm.scale("aim_progress_scale", 0.05)
        self.follow_scale = rm.scale("slider_follow_scale", 0.02)
        self.ghost_penalty = rm.scale("ghost_click_penalty", 0.05)
        self.idle_hold_penalty = rm.scale("idle_hold_penalty", 0.0)
        self._read_curve()
        return True

    # ----------------------------------------------------------

    def _aim_target(self, current_time):
        """
        Returns (position, id, active_slider).

        - A running slider  -> its ball (so the agent is pulled along it)
        - Otherwise         -> the next unresolved object, if it is close
                               enough in time to be worth moving to
        """
        env = self.env.unwrapped
        objects = self.game.game_state.objects
        lookahead = self.game.game_state.approach_time

        for index in range(env._ptr, len(objects)):
            obj = objects[index]

            if obj["hit"] or obj["miss"]:
                continue

            if obj["type"] == "slider" and obj.get("started", False):
                return slider_position(obj, current_time), index, obj

            if obj["time"] - current_time > lookahead:
                return None, None, None

            return (obj["x"], obj["y"]), index, None

        return None, None, None

    # ----------------------------------------------------------

    def _object_due(self, current_time):
        """True if an object's 300 (great) hit window is open at current_time."""
        objects = self.game.game_state.objects
        window = self.game.game_state.hit_window[0]

        for index in range(self.env.unwrapped._ptr, len(objects)):
            obj = objects[index]
            if obj["time"] - window > current_time:
                return False
            if obj["hit"] or obj["miss"] or obj.get("started", False):
                continue
            if abs(obj["time"] - current_time) <= window:
                return True
        return False

    def step(self, action):
        env = self.env.unwrapped
        time_before = env.current_time
        keys_before = dict(self.game.held_inputs)
        due_before = self._object_due(time_before)

        observation, _, terminated, truncated, info = self.env.step(action)

        events = self.game.get_events()

        env = self.env.unwrapped
        position = (float(env.cursor[0]), float(env.cursor[1]))
        current_time = env.current_time

        target, target_id, active_slider = self._aim_target(current_time)

        self.movement_analyzer.update(
            position=position,
            current_time=current_time,
            target_position=target,
        )
        self.movement_analyzer.process_events(events)

        aim_progress = self.movement_analyzer.update_aim_progress(
            position=position,
            target_position=target,
            target_id=target_id,
        )

        # ---- event rewards ----
        reward, breakdown = self.reward_manager.calculate(events)

        # ---- aim progress (per step) ----
        # update_aim_progress is clipped to +-0.05; rescale to aim_scale.
        before = breakdown["aim_precision"]
        self.reward_manager.add_reward(
            breakdown, "aim_precision", aim_progress * (self.aim_scale / 0.05)
        )
        reward += breakdown["aim_precision"] - before

        # ---- slider follow (per step) ----
        if active_slider is not None:
            before = breakdown["slider_follow"]
            sign = 1.0 if active_slider.get("tracking") else -1.0
            self.reward_manager.add_reward(
                breakdown, "slider_follow", sign * self.follow_scale
            )
            reward += breakdown["slider_follow"] - before

        # ---- style: curved movement in free time ----
        if self.curve_weight > 0 and env.agent_controls_aim and target_id is not None \
                and active_slider is None:
            score = self._curve_score(env, target, target_id, current_time)
            if score is not None:
                before = breakdown["style_curve"]
                self.reward_manager.add_reward(
                    breakdown, "style_curve", self.curve_weight * score
                )
                reward += breakdown["style_curve"] - before

        # ---- ghost clicks (per step, standard mode only) ----
        if env.agent_controls_keys:
            keys_now = self.game.held_inputs
            pressed = any(
                keys_now[k] and not keys_before[k] for k in ("z", "x")
            )
            if pressed and not due_before:
                before = breakdown["tapping_efficiency"]
                self.reward_manager.add_reward(
                    breakdown, "tapping_efficiency", -self.ghost_penalty
                )
                reward += breakdown["tapping_efficiency"] - before
                info["ghost_click"] = True
                self._ghosts += 1

        # ---- idle holding (per step, standard mode only) ----
        if env.agent_controls_keys and self.idle_hold_penalty > 0:
            sliding = any(
                o.get("started", False) and not (o["hit"] or o["miss"])
                for o in self.game.game_state.objects[env._ptr: env._ptr + 6]
                if o["type"] == "slider"
            )
            held = self.game.held_inputs
            if (held["z"] or held["x"]) and not due_before and not sliding:
                before = breakdown["tapping_efficiency"]
                self.reward_manager.add_reward(
                    breakdown, "tapping_efficiency", -self.idle_hold_penalty
                )
                reward += breakdown["tapping_efficiency"] - before

        # ---- info ----
        info = dict(info)
        info["events"] = events
        info["reward_breakdown"] = breakdown
        info["aim_progress"] = aim_progress

        for name, value in breakdown.items():
            self._bsum[name] = self._bsum.get(name, 0.0) + float(value)

        if terminated or truncated:
            info.update(self._episode_stats())
            info["breakdown_episode"] = dict(self._bsum)

        return observation, float(reward), terminated, truncated, info

    # ----------------------------------------------------------

    def _episode_stats(self):
        state = self.game.game_state
        judged = (
            state.count_300 + state.count_100 + state.count_50 + state.misses
        )
        total = max(self._objects_total, 1)
        return {
            "accuracy": float(state.accuracy),
            "misses": int(state.misses),
            "max_combo": int(state.max_combo),
            "completion": judged / total,
            "ghost_per_object": self._ghosts / total,
            "count_300": int(state.count_300),
            "count_100": int(state.count_100),
            "count_50": int(state.count_50),
        }
