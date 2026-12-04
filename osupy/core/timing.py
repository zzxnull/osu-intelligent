import math

def distance(pos1, pos2):
    return math.hypot(
        pos2[0] - pos1[0],
        pos2[1] - pos1[1]
    )

def slider_length(slider):
    return distance(
        (slider["x"], slider["y"]),
        (slider["end_x"], slider["end_y"])
    )

def slider_duration(slider):
    return max(0, slider["end_time"] - slider["time"])

def slider_speed(slider):
    duration = slider_duration(slider)

    if duration <= 0:
        return 0

    return slider_length(slider) / duration

def slider_progress(slider, current_time):
    duration = slider_duration(slider)

    if duration <= 0:
        return 1.0

    progress = (
        current_time - slider["time"]
    ) / duration

    return max(0.0, min(progress, 1.0))

def slider_position(slider, current_time):
    progress = slider_progress(slider, current_time)

    x = slider["x"] + (
        slider["end_x"] - slider["x"]
    ) * progress

    y = slider["y"] + (
        slider["end_y"] - slider["y"]
    ) * progress

    return x, y