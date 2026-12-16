import numpy as np
from gymnasium import spaces


class OsuPyAdapter:
    """
    Converts the OsuPy game context into a fixed-size observation.

    The key idea: everything about objects is expressed RELATIVE TO THE
    CURSOR. The agent never has to learn "where am I vs. where is the
    circle" from two absolute coordinates; it is handed the vector.

    Layout (default max_upcoming=5 -> 52 values, 57 with fine_time)
    --------------------------------------------------------------
    GLOBAL [6]
      0,1  cursor x, y                  (0..1, to know where the walls are)
      2,3  cursor velocity x, y         (/ velocity_scale, clipped to +-1)
      4,5  key Z / key X held           (0 or 1)

    ACTIVE SLIDER [6]   (slider whose head was hit and is still running)
      0    active flag                  (0 / 1)
      1,2  ball position - cursor       (/ playfield size, +-1)
      3,4  ball position in 100 ms - cursor
      5    time left                    (/ time_scale, 0..1)

    UPCOMING OBJECTS [8 each], chronological, resolved objects removed
      0    present flag                 (0 = padding)
      1,2  start position - cursor      (/ playfield size, +-1)
      3    type                         (0 circle, 1 slider)
      4    time until start             (/ time_scale, +-1; <0 = late)
      5,6  end position - cursor        (sliders; = start for circles)
      7    duration                     (/ time_scale, 0..1)

    FINE TIME [max_upcoming]  (only if fine_time=True)
      time until start of each upcoming object, / fine_scale (150 ms)
    """

    OBJECT_FEATURES = 8
    GLOBAL_FEATURES = 6
    SLIDER_FEATURES = 6

    def __init__(
        self,
        play_width=512,
        play_height=384,
        max_upcoming=5,
        time_scale=1000,
        velocity_scale=2500.0,
        fine_time=False,
        fine_scale=150.0,
        **_ignored,  # old kwargs (combo_scale, miss_scale) are accepted
    ):
        self.play_width = play_width
        self.play_height = play_height
        self.max_upcoming = max_upcoming
        self.time_scale = time_scale
        self.velocity_scale = velocity_scale
        # Extra high-resolution "time until hit" per upcoming object
        # (+-fine_scale ms -> +-1). Needed when the agent must click on its
        # own: the normal time feature spans 1000 ms, so a +-60 ms hit window
        # is only ~0.06 of its range.
        self.fine_time = fine_time
        self.fine_scale = fine_scale

        self.observation_size = (
            self.GLOBAL_FEATURES
            + self.SLIDER_FEATURES
            + max_upcoming * self.OBJECT_FEATURES
            + (max_upcoming if fine_time else 0)
        )

        self.observation_space = spaces.Box(
            low=-1.0,
            high=1.0,
            shape=(self.observation_size,),
            dtype=np.float32,
        )

    # ------------------------------------------------------------

    def _rel(self, x, y, cursor):
        return [
            (x - cursor[0]) / self.play_width,
            (y - cursor[1]) / self.play_height,
        ]

    def _encode_object(self, obj, cursor, current_time):
        if obj is None:
            return [0.0] * self.OBJECT_FEATURES

        is_slider = obj.get("type") == "slider"

        x = obj.get("x", 0.0)
        y = obj.get("y", 0.0)
        start = obj.get("time", current_time)

        if is_slider:
            end_x = obj.get("end_x", x)
            end_y = obj.get("end_y", y)
            end = obj.get("end_time", start)
        else:
            end_x, end_y, end = x, y, start

        rx, ry = self._rel(x, y, cursor)
        ex, ey = self._rel(end_x, end_y, cursor)

        return [
            1.0,
            rx,
            ry,
            1.0 if is_slider else 0.0,
            (start - current_time) / self.time_scale,
            ex,
            ey,
            (end - start) / self.time_scale,
        ]

    # ------------------------------------------------------------

    def encode(self, context):
        cursor = context["cursor"]
        t = context["time"]

        vx, vy = context.get("cursor_velocity", (0.0, 0.0))
        held_z, held_x = context.get("held", (False, False))

        obs = [
            cursor[0] / self.play_width,
            cursor[1] / self.play_height,
            vx / self.velocity_scale,
            vy / self.velocity_scale,
            float(held_z),
            float(held_x),
        ]

        # Active slider block
        active = context.get("active_slider")
        ball = context.get("slider_ball")

        if active is not None and ball is not None:
            future = context.get("slider_ball_future") or ball
            obs += [1.0]
            obs += self._rel(ball[0], ball[1], cursor)
            obs += self._rel(future[0], future[1], cursor)
            obs += [
                max(0.0, (active["end_time"] - t) / self.time_scale)
            ]
        else:
            obs += [0.0] * self.SLIDER_FEATURES

        # Upcoming objects
        upcoming = context.get("upcoming_objects", [])

        for i in range(self.max_upcoming):
            obj = upcoming[i] if i < len(upcoming) else None
            obs += self._encode_object(obj, cursor, t)

        if self.fine_time:
            for i in range(self.max_upcoming):
                if i < len(upcoming):
                    dt = upcoming[i].get("time", t) - t
                    obs.append(dt / self.fine_scale)
                else:
                    obs.append(1.0)

        return np.clip(
            np.asarray(obs, dtype=np.float32), -1.0, 1.0
        )
