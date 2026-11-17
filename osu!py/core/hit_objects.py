from dataclasses import dataclass
from typing import Union

@dataclass
class HitObject:
    x: float
    y: float
    time_ms: float
    new_combo: bool = False

    @property
    def position(self):
        return (self.x, self.y)


@dataclass
class Circle(HitObject):
    pass

@dataclass
class Slider(HitObject):
    end_x: float = 0
    end_y: float = 0
    end_time_ms: float = 0

    @property
    def end_position(self):
        return (self.end_x, self.end_y)

    @property
    def duration_ms(self):
        return max(0, self.end_time_ms - self.time_ms)

# Create
def create_circle(x, y, time, new_combo, combo_number, color_index):
    return {
        "type": "circle",
        "x": x,
        "y": y,
        "time": time,
        "hit": False,
        "miss": False,
        "combo_number": combo_number,
        "color_index": color_index,
        "new_combo": new_combo
    }

def create_slider(
    x, y, time,
    end_x, end_y, end_time,
    new_combo, combo_number, color_index
):
    return {
        "type": "slider",
        "x": x,
        "y": y,
        "time": time,
        "end_x": end_x,
        "end_y": end_y,
        "end_time": end_time,
        "hit": False,
        "miss": False,
        "started": False,
        "completed": False,
        "tracking": False,
        "combo_number": combo_number,
        "color_index": color_index,
        "new_combo": new_combo
    }

AnyHitObject = Union[Circle, Slider]