import gymnasium as gym

from core.timing import slider_position
from analysis.movement_analyzer import MovementAnalyzer

# Keys copied to the top level of `info` when an episode ends. VecMonitor
# stores them in monitor.csv and TensorBoard logging reads them.
EPISODE_INFO_KEYS = ("accuracy", "misses", "max_combo", "completion")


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

        self.movement_analyzer = MovementAnalyzer(
            max_cursor_speed=max_cursor_speed
        )

        self._objects_total = 0

    # ----------------------------------------------------------

    def reset(self, *, seed=None, options=None):
        self.reward_manager.reset()
        self.movement_analyzer.reset()

        obs, info = self.env.reset(seed=seed, options=options)

        self.game.get_events()  # drop anything emitted during reset
        self._objects_total = len(self.game.game_state.objects)

        return obs, info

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

    def step(self, action):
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

        # ---- info ----
        info = dict(info)
        info["events"] = events
        info["reward_breakdown"] = breakdown
        info["aim_progress"] = aim_progress

        if terminated or truncated:
            info.update(self._episode_stats())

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
            "count_300": int(state.count_300),
            "count_100": int(state.count_100),
            "count_50": int(state.count_50),
        }
