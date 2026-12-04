import sys
from pathlib import Path
import numpy as np
from gymnasium import spaces

# Find osu-intelligent/
ROOT_DIR = Path(__file__).resolve().parents[2]

# Add osupy/ to Python's import paths
OSUPY_DIR = ROOT_DIR / "osupy"
sys.path.insert(0, str(OSUPY_DIR))

# Import the actual game context function
from core.game_context import get_game_context

class OsuPyAdapter:
    """
    Converts OsuPy game context into a fixed-size numerical observation
    suitable for Gymnasium / Stable-Baselines3.
    """

    def __init__(
        self,
        play_width=512,
        play_height=384,
        max_upcoming=5,
        time_scale=5000,
        combo_scale=1000,
        miss_scale=100,
    ):
        self.play_width = play_width
        self.play_height = play_height

        self.max_upcoming = max_upcoming

        self.time_scale = time_scale
        self.combo_scale = combo_scale
        self.miss_scale = miss_scale

        # ============================================================
        # OBSERVATION STRUCTURE
        # ============================================================
        #
        # Layout:
        #
        # [0:2]   Cursor position                  (2 values)
        # [2:5]   Player statistics                (3 values)
        # [5:12]  Previous hit object              (7 values)
        # [12:47] Five upcoming hit objects        (5 * 7 values)
        #
        # ------------------------------------------------------------
        # CURSOR POSITION [0:2]:
        # 
        # [0] Cursor X position, normalized to 0.0 - 1.0
        # [1] Cursor Y position, normalized to 0.0 - 1.0
        #
        # ------------------------------------------------------------
        # PLAYER STATISTICS [2:5]:
        # 
        # [2] Current combo, normalized by combo_scale
        # [3] Current accuracy, normalized to 0.0 - 1.0
        # [4] Total misses, normalized by miss_scale
        #
        # ------------------------------------------------------------
        # PREVIOUS HIT OBJECT [5:12]
        # Describes the most recently completed object:
        # 
        # [5]  Object X position, normalized to 0.0 - 1.0
        # [6]  Object Y position, normalized to 0.0 - 1.0
        # [7]  Object type:
        #        0.0 = Empty / no object
        #        0.5 = Circle
        #        1.0 = Slider
        # [8]  Time difference between object start and current time.
        #      Negative values indicate an object from the past.
        # [9]  Object end X position, normalized to 0.0 - 1.0 (For sliders)
        # [10] Object end Y position, normalized to 0.0 - 1.0 (For sliders)
        # [11] Object duration, normalized by time_scale (For sliders)
        #
        # ------------------------------------------------------------
        # UPCOMING HIT OBJECTS [12:47]:
        # 
        # Contains information about the next five objects.
        # Each object uses the same 7-value structure as above.
        #
        # Objects are ordered chronologically.
        # Missing objects are represented by seven zeroes:
        #
        # Each object contains:
        #   - Starting position (X, Y)
        #   - Object type (circle or slider)
        #   - Time until object starts
        #   - Ending position (X, Y)
        #   - Object duration
        #
        # ------------------------------------------------------------
        # TOTAL: 2 + 3 + 7 + (5 * 7) = 47 VALUES
        # ============================================================

        self.observation_size = 2 + 3 + 7 + (max_upcoming * 7)

        self.observation_space = spaces.Box(
            low=-1.0,
            high=1.0,
            shape=(self.observation_size,),
            dtype=np.float32,
        )

    def normalize_position(self, x, y):
        return [
            np.clip(x / self.play_width, 0.0, 1.0),
            np.clip(y / self.play_height, 0.0, 1.0),
        ]

    def encode_object(self, obj, current_time):
        """
        Encodes one circle or slider into 7 values.

        [x, y, type, delta_time, end_x, end_y, duration]
        """

        if obj is None:
            return [0.0] * 7

        obj_type = obj.get("type", "circle")

        # Support both x/y and start_x/start_y naming.
        x = obj.get("x", obj.get("start_x", 0))
        y = obj.get("y", obj.get("start_y", 0))

        if obj_type == "slider":
            end_x = obj.get("end_x", x)
            end_y = obj.get("end_y", y)
            end_time = obj.get("end_time", obj.get("time", current_time))
            type_value = 1.0
        else:
            end_x = x
            end_y = y
            end_time = obj.get("time", current_time)
            type_value = 0.5

        start_time = obj.get("time", obj.get("start_time", current_time))

        delta_time = (start_time - current_time) / self.time_scale
        duration = (end_time - start_time) / self.time_scale

        position = self.normalize_position(x, y)
        end_position = self.normalize_position(end_x, end_y)

        return [
            position[0],
            position[1],
            type_value,
            np.clip(delta_time, -1.0, 1.0),
            end_position[0],
            end_position[1],
            np.clip(duration, 0.0, 1.0),
        ]

    def encode(self, context):
        """
        Converts get_game_context() output into a NumPy observation.
        """

        observation = []

        # Cursor position
        cursor = context["cursor"]

        observation.extend(
            self.normalize_position(cursor[0], cursor[1])
        )

        # Game statistics
        combo = context.get("combo", 0)
        accuracy = context.get("accuracy", 0)
        misses = context.get("misses", 0)

        # Support accuracy expressed as either 0-1 or 0-100.
        if accuracy > 1:
            accuracy /= 100.0

        observation.extend([
            np.clip(combo / self.combo_scale, 0.0, 1.0),
            np.clip(accuracy, 0.0, 1.0),
            np.clip(misses / self.miss_scale, 0.0, 1.0),
        ])

        # Previous object
        previous = self.encode_object(
            context.get("previous_object"),
            context["time"],
        )

        observation.extend(previous)

        # Upcoming objects
        upcoming = context.get("upcoming_objects", [])

        for i in range(self.max_upcoming):
            if i < len(upcoming):
                encoded = self.encode_object(
                    upcoming[i],
                    context["time"],
                )
            else:
                encoded = [0.0] * 7

            observation.extend(encoded)

        return np.array(observation, dtype=np.float32)