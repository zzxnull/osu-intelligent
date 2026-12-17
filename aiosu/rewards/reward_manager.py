import json
from pathlib import Path


OBJECTIVES = {
    "hit_quality",
    "timing_precision",
    "combo",
    "slider_tracking",
    "slider_follow",
    "style_curve",
    "aim_precision",
    "movement_smoothness",
    "cursor_speed",
    "tapping_efficiency"
}


class RewardManager:

    def __init__(self, config):
        # Older reward.json copies lack newer objectives: add them disabled
        # (style_curve is enabled: curve_weight, default 0, is its real switch).
        if isinstance(config.get("objectives"), dict):
            for name in OBJECTIVES:
                config["objectives"].setdefault(
                    name, {"enabled": name == "style_curve", "weight": 1.0})
        self.config = config
        self.validate_config()

        self.combo = 0

    # --------------------------------------------------
    # CONFIGURATION
    # --------------------------------------------------

    @classmethod
    def from_file(cls, path):
        path = Path(path)

        if not path.exists():
            raise FileNotFoundError(path)

        with path.open("r", encoding="utf-8") as file:
            config = json.load(file)

        return cls(config)

    def validate_config(self):
        config = self.config

        if config.get("version") != 1:
            raise ValueError("Unsupported reward config version.")

        if not isinstance(config.get("name"), str):
            raise ValueError("Reward profile needs a name.")

        if not isinstance(config.get("objectives"), dict):
            raise ValueError("Objectives must be a dictionary.")

        if set(config["objectives"]) != OBJECTIVES:
            raise ValueError("Invalid or missing reward objectives.")

        if (
            isinstance(config.get("timing_scale_ms"), bool)
            or not isinstance(config.get("timing_scale_ms"), (int, float))
            or config["timing_scale_ms"] <= 0
        ):
            raise ValueError("timing_scale_ms must be positive.")

        if (
            type(config.get("combo_target")) is not int
            or config["combo_target"] <= 0
        ):
            raise ValueError("combo_target must be a positive integer.")

        for name, objective in config["objectives"].items():

            if not isinstance(objective, dict):
                raise ValueError(f"{name} must be an object.")

            if set(objective) != {"enabled", "weight"}:
                raise ValueError(f"Invalid fields in {name}.")

            if type(objective["enabled"]) is not bool:
                raise ValueError(f"{name}.enabled must be boolean.")

            weight = objective["weight"]

            if (
                isinstance(weight, bool)
                or not isinstance(weight, (int, float))
                or weight < 0
            ):
                raise ValueError(f"{name}.weight must be non-negative.")

    # --------------------------------------------------
    # HELPERS
    # --------------------------------------------------

    def enabled(self, objective):
        return self.config["objectives"][objective]["enabled"]

    def weight(self, objective):
        return self.config["objectives"][objective]["weight"]

    def add_reward(self, breakdown, objective, value):
        if self.enabled(objective):
            breakdown[objective] += self.weight(objective) * value

    def reset(self):
        self.combo = 0

    def scale(self, name, default):
        """Optional top-level numeric tuning value from the reward JSON."""
        return float(self.config.get(name, default))

    # --------------------------------------------------
    # GET / SET
    # --------------------------------------------------

    def get_aim_target(self):
        """
        Returns (target_position, target_id).

        Only selects the next unresolved object.
        Active sliders do not receive aim-progress rewards.
        """

        current_time = self.env.unwrapped.current_time
        objects = self.game.game_state.objects

        for index, obj in enumerate(objects):

            if obj.get("hit", False) or obj.get("miss", False):
                continue

            # An active slider is handled by slider tracking.
            if obj["type"] == "slider" and obj.get("started", False):
                return None, None

            # Don't encourage chasing objects too far in advance.
            time_until = obj["time"] - current_time

            if time_until > 1000:
                return None, None

            # Circle or slider starting position.
            target_position = (
                obj["x"],
                obj["y"]
            )

            return target_position, index

        return None, None

    # --------------------------------------------------
    # EVENT REWARDS
    # --------------------------------------------------

    def process_event(self, event, breakdown):

        event_type = event["type"]

        # Successful circle or slider head
        if event_type in ("circle_hit", "slider_start"):

            result = event.get("result", 300)

            # 300 = 1.0
            # 100 = 0.333
            # 50  = 0.167
            hit_quality = max(0.0, min(result / 300.0, 1.0))

            self.add_reward(
                breakdown,
                "hit_quality",
                hit_quality
            )

            # Timing precision
            timing_error = abs(event.get("timing_error", 0))

            timing_scale = self.config["timing_scale_ms"]

            timing_quality = max(
                0.0,
                1.0 - timing_error / timing_scale
            )

            self.add_reward(
                breakdown,
                "timing_precision",
                timing_quality
            )

            # Combo
            self.combo += 1

            combo_quality = min(
                self.combo / self.config["combo_target"],
                1.0
            )

            self.add_reward(
                breakdown,
                "combo",
                combo_quality
            )

        # Missed object
        elif event_type == "object_miss":

            self.add_reward(
                breakdown,
                "hit_quality",
                -1.0
            )

            self.combo = 0

        # Slider completion or break
        elif event_type in ("slider_complete", "slider_break"):

            quality = max(
                0.0,
                min(event.get("tracking_quality", 0.0), 1.0)
            )

            # Convert quality from [0, 1] to [-1, 1].
            tracking_reward = quality * 2.0 - 1.0

            self.add_reward(
                breakdown,
                "slider_tracking",
                tracking_reward
            )

            if event_type == "slider_break":

                self.add_reward(
                    breakdown,
                    "hit_quality",
                    -1.0
                )

                self.combo = 0

    # --------------------------------------------------
    # METRIC REWARDS
    # --------------------------------------------------

    def process_metrics(self, metrics, breakdown):

        metric_objectives = {
            "aim_precision": "aim_precision",
            "movement_smoothness": "movement_smoothness",
            "cursor_speed": "cursor_speed",
            "tapping_efficiency": "tapping_efficiency"
        }

        for objective, metric_name in metric_objectives.items():

            if not self.enabled(objective):
                continue

            # Metrics are optional until their analyzers exist.
            if metric_name not in metrics:
                continue

            value = metrics[metric_name]

            if not isinstance(value, (int, float)) or isinstance(value, bool):
                raise ValueError(f"{metric_name} must be numeric.")

            if not 0.0 <= value <= 1.0:
                raise ValueError(f"{metric_name} must be between 0 and 1.")

            # Convert [0, 1] to [-1, 1].
            normalized_reward = value * 2.0 - 1.0

            self.add_reward(
                breakdown,
                objective,
                normalized_reward
            )

    # --------------------------------------------------
    # MAIN REWARD CALCULATION
    # --------------------------------------------------

    def calculate(self, events, metrics=None):

        if metrics is None:
            metrics = {}

        breakdown = {
            objective: 0.0
            for objective in OBJECTIVES
        }

        for event in events:
            self.process_event(event, breakdown)

        self.process_metrics(metrics, breakdown)

        total_reward = sum(breakdown.values())

        return total_reward, breakdown