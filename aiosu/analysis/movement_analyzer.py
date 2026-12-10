import math
from collections import deque


class MovementAnalyzer:

    def __init__(
        self,
        max_cursor_speed=1800.0,
        max_acceleration=8000.0,
        max_jerk=40000.0,
        max_kps=10.0,
        target_tolerance=32.0,
        history_size=100
    ):
        self.max_cursor_speed = max_cursor_speed
        self.max_acceleration = max_acceleration
        self.max_jerk = max_jerk
        self.max_kps = max_kps
        self.target_tolerance = target_tolerance

        self.history_size = history_size

        self.reset()

    # --------------------------------------------------
    # RESET
    # --------------------------------------------------

    def reset(self):

        self.previous_target_id = None
        self.previous_target_distance = None

        self.previous_position = None
        self.previous_velocity = None
        self.previous_acceleration = None
        self.previous_time = None

        self.start_time = None
        self.current_time = None

        self.velocity_history = deque(maxlen=self.history_size)
        self.acceleration_history = deque(maxlen=self.history_size)
        self.jerk_history = deque(maxlen=self.history_size)

        self.aim_distances = []

        self.key_presses = []
        self.key_releases = []

        self.last_pressed_key = None
        self.alternations = 0

    # --------------------------------------------------
    # MOVEMENT
    # --------------------------------------------------

    def update(self, position, current_time, target_position=None):

        x, y = position

        if self.start_time is None:
            self.start_time = current_time

        self.current_time = current_time

        if self.previous_time is not None:

            dt = (current_time - self.previous_time) / 1000.0

            # Avoid invalid or extremely small time intervals.
            if dt > 0:

                dx = x - self.previous_position[0]
                dy = y - self.previous_position[1]

                # Velocity
                vx = dx / dt
                vy = dy / dt

                speed = math.hypot(vx, vy)

                self.velocity_history.append(speed)

                # Acceleration
                if self.previous_velocity is not None:

                    ax = (vx - self.previous_velocity[0]) / dt
                    ay = (vy - self.previous_velocity[1]) / dt

                    acceleration = math.hypot(ax, ay)

                    self.acceleration_history.append(acceleration)

                    # Jerk
                    if self.previous_acceleration is not None:

                        jx = (
                            ax - self.previous_acceleration[0]
                        ) / dt

                        jy = (
                            ay - self.previous_acceleration[1]
                        ) / dt

                        jerk = math.hypot(jx, jy)

                        self.jerk_history.append(jerk)

                    self.previous_acceleration = (ax, ay)

                self.previous_velocity = (vx, vy)

        self.previous_position = (x, y)
        self.previous_time = current_time

        # Aim precision
        if target_position is not None:

            tx, ty = target_position

            distance = math.hypot(
                x - tx,
                y - ty
            )

            self.aim_distances.append(distance)

    # --------------------------------------------------
    # AIM PROGRESS
    # --------------------------------------------------

    def update_aim_progress(self, position, target_position, target_id):
        """
        Rewards movement toward the current target.

        Returns a small positive reward when getting closer,
        and a negative reward when moving farther away.
        """

        if target_position is None:
            self.previous_target_id = None
            self.previous_target_distance = None
            return 0.0

        x, y = position
        tx, ty = target_position

        distance = math.hypot(x - tx, y - ty)

        # A new target should establish a baseline,
        # not generate an artificial reward.
        if target_id != self.previous_target_id:
            self.previous_target_id = target_id
            self.previous_target_distance = distance
            return 0.0

        if self.previous_target_distance is None:
            self.previous_target_distance = distance
            return 0.0

        distance_change = (
            self.previous_target_distance - distance
        )

        self.previous_target_distance = distance

        progress = distance_change / max(self.target_tolerance, 1.0)

        # Keep individual rewards small.
        return max(-0.05, min(progress * 0.05, 0.05))

    # --------------------------------------------------
    # TAPPING EVENTS
    # --------------------------------------------------

    def process_events(self, events):

        for event in events:

            event_type = event["type"]

            if event_type == "key_press":

                key = event["key"].lower()
                timestamp = event["time"]

                self.key_presses.append({
                    "key": key,
                    "time": timestamp
                })

                # Track alternation between Z and X.
                if (
                    self.last_pressed_key is not None
                    and key != self.last_pressed_key
                ):
                    self.alternations += 1

                self.last_pressed_key = key

            elif event_type == "key_release":

                self.key_releases.append({
                    "key": event["key"].lower(),
                    "time": event["time"]
                })

    # --------------------------------------------------
    # METRICS
    # --------------------------------------------------

    def calculate_aim_precision(self):

        if not self.aim_distances:
            return 0.0

        scores = [
            math.exp(-distance / self.target_tolerance)
            for distance in self.aim_distances
        ]

        return sum(scores) / len(scores)

    def calculate_movement_smoothness(self):

        if not self.acceleration_history:
            return 0.0

        avg_acceleration = (
            sum(self.acceleration_history)
            / len(self.acceleration_history)
        )

        acceleration_score = max(
            0.0,
            1.0 - avg_acceleration / self.max_acceleration
        )

        if not self.jerk_history:
            return acceleration_score

        avg_jerk = (
            sum(self.jerk_history)
            / len(self.jerk_history)
        )

        jerk_score = max(
            0.0,
            1.0 - avg_jerk / self.max_jerk
        )

        return (
            acceleration_score * 0.5
            + jerk_score * 0.5
        )

    def calculate_cursor_speed(self):

        if not self.velocity_history:
            return 0.0

        avg_speed = (
            sum(self.velocity_history)
            / len(self.velocity_history)
        )

        return min(
            avg_speed / self.max_cursor_speed,
            1.0
        )

    def calculate_tapping_efficiency(self):

        if len(self.key_presses) < 2:
            return 0.0

        elapsed = (
            self.current_time - self.start_time
        ) / 1000.0

        if elapsed <= 0:
            return 0.0

        kps = len(self.key_presses) / elapsed

        # Penalize exceeding the configured KPS limit.
        speed_score = min(
            self.max_kps / max(kps, 0.001),
            1.0
        )

        intervals = []

        for i in range(1, len(self.key_presses)):

            dt = (
                self.key_presses[i]["time"]
                - self.key_presses[i - 1]["time"]
            )

            if dt > 0:
                intervals.append(dt)

        if not intervals:
            consistency_score = 0.0

        else:
            average = sum(intervals) / len(intervals)

            variance = sum(
                (interval - average) ** 2
                for interval in intervals
            ) / len(intervals)

            std_dev = math.sqrt(variance)

            # Lower timing variation = higher consistency.
            consistency_score = 1.0 / (
                1.0 + std_dev / max(average, 1.0)
            )

        return speed_score * consistency_score

    def calculate_alternation_ratio(self):

        if len(self.key_presses) < 2:
            return 0.0

        possible_alternations = len(self.key_presses) - 1

        return (
            self.alternations / possible_alternations
        )

    # --------------------------------------------------
    # RESULTS
    # --------------------------------------------------

    def get_metrics(self):

        return {
            "aim_precision": self.calculate_aim_precision(),
            "movement_smoothness": self.calculate_movement_smoothness(),
            "cursor_speed": self.calculate_cursor_speed(),
            "tapping_efficiency": self.calculate_tapping_efficiency(),
            "alternation_ratio": self.calculate_alternation_ratio()
        }

    def get_raw_data(self):

        return {
            "average_speed": self._average(self.velocity_history),
            "average_acceleration": self._average(self.acceleration_history),
            "average_jerk": self._average(self.jerk_history),
            "average_aim_distance": self._average_distance(),
            "key_presses": len(self.key_presses),
            "key_releases": len(self.key_releases),
            "alternations": self.alternations
        }

    # --------------------------------------------------
    # HELPERS
    # --------------------------------------------------

    @staticmethod
    def _average(values):

        if not values:
            return 0.0

        return sum(values) / len(values)

    def _average_distance(self):

        if not self.aim_distances:
            return 0.0

        return sum(self.aim_distances) / len(self.aim_distances)