from pathlib import Path
from config.settings import DEFAULT_CS, DEFAULT_AR, DEFAULT_OD, COMBO_COLORS
from core.difficulty import calculate_difficulty
from core.hit_objects import create_circle, create_slider

def apply_difficulty_modifier(value, difficultyModifier):
    if difficultyModifier == 1: # HR
        value *= 1.4
    elif difficultyModifier == -1: # EZ
        value *= 0.5
    return min(max(value, 0), 10)

def get_radius_from_cs(cs_value, difficultyModifier):
    cs_value = apply_difficulty_modifier(cs_value, difficultyModifier)
    return 54.4 - (4.48 * cs_value)

def get_approach_time_from_ar(ar_value, speedModifier, difficultyModifier):
    ar_value = apply_difficulty_modifier(ar_value, difficultyModifier)
    if ar_value < 5:
        return (1200 + (120 * (5 - ar_value))) / speedModifier
    elif ar_value > 5:
        return (1200 - (150 * (ar_value - 5))) / speedModifier
    return 1200 / speedModifier

def get_hit_window_from_od(od_value, speedModifier, difficultyModifier):
    od_value = apply_difficulty_modifier(od_value, difficultyModifier)
    great = (79.5 - (6 * od_value)) / speedModifier
    ok = (139.5 - (8 * od_value)) / speedModifier
    meh = (199.5 - (10 * od_value)) / speedModifier
    return [great, ok, meh]

def get_difficulty(filename, speed_modifier, difficulty_modifier, hidden_modifier):
    circle_radius = get_radius_from_cs(DEFAULT_CS, 0)

    with open(filename, "r") as file:
        for line in file:
            line = line.strip()

            if not line or line.startswith("#"):
                continue

            if line.startswith(":"):
                param, value = line.split(",")

                if param == ":CS":
                    value = float(value)
                    circle_radius = get_radius_from_cs(value, difficulty_modifier)

    return calculate_difficulty(filename, circle_radius, speed_modifier, hidden_modifier)

def get_beatmap_length(filename):
    length = 0
    with open(filename, "r", encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            line = line.strip()
            if line.startswith("C") or line.startswith("S"):
                length += 1

    return length

def get_beatmap_od(filename):
    with open(filename, "r", encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            if line.startswith(":OD"):
                param, value = line.split(",", 1)
                value = value.strip()
                if param == ":OD":
                    return float(value)

# Load map and object, applies speed modifier
def load_beatmap(filename, game_state):
    filename = Path(filename)

    if not filename.is_absolute():
        filename = Path(__file__).resolve().parents[1] / filename

    if not filename.is_file():
        raise FileNotFoundError(f"Beatmap not found: {filename}")

    speedModifier = game_state.settings["speed_modifier"]
    difficultyModifier = game_state.settings["difficulty_modifier"]

    circle_radius = get_radius_from_cs(DEFAULT_CS, 0)
    approach_time = get_approach_time_from_ar(DEFAULT_AR, 1, 0)
    hit_window = get_hit_window_from_od(DEFAULT_OD, 1, 0)

    map_objects = []
    combo_color_index = 0
    combo_number = 1

    with open(filename, "r", encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            line = line.strip()

            if not line or line.startswith("#"):
                continue

            try:
                # Metadata
                if line.startswith(":"):
                    param, value = line.split(",", 1)
                    value = value.strip()

                    match param:
                        case ":AUDIO":
                            game_state.current_map_audio = value

                        case ":CS":
                            value = float(value)
                            game_state.current_map_CS = value
                            circle_radius = get_radius_from_cs(value, difficultyModifier)

                        case ":AR":
                            value = float(value)
                            game_state.current_map_AR = value
                            approach_time = get_approach_time_from_ar(value, speedModifier, difficultyModifier)

                        case ":OD":
                            value = float(value)
                            game_state.current_map_OD = value
                            hit_window = get_hit_window_from_od(value, speedModifier, difficultyModifier)

                    continue

                parts = [p.strip() for p in line.split(",")]

                object_type = parts[0].upper()

                if object_type == "C":
                    parts = parts[1:]

                # Circle
                if object_type in ("C", ""):
                    x = float(parts[0])
                    y = float(parts[1])
                    time = float(parts[2]) / speedModifier

                    is_new_combo = (
                        len(parts) > 3
                        and parts[3].lower() in ["1", "true", "nc", "yes"]
                    )

                    end_x = end_y = end_time = None

                # Slider
                elif object_type == "S":
                    x = float(parts[1])
                    y = float(parts[2])
                    time = float(parts[3]) / speedModifier

                    end_x = float(parts[4])
                    end_y = float(parts[5])
                    end_time = float(parts[6]) / speedModifier

                    if end_time <= time:
                        raise ValueError("Slider end time must be after start time.")

                    is_new_combo = (
                        parts[7].lower() in ["1", "true", "nc", "yes"]
                    )

                else:
                    raise ValueError(f"Unknown object type: {object_type}")

                # Combo transitions (unchanged)
                if is_new_combo and map_objects:
                    combo_number = 1
                    combo_color_index = (
                        combo_color_index + 1
                    ) % len(COMBO_COLORS)

                elif map_objects:
                    combo_number += 1

                else:
                    combo_number = 1
                    combo_color_index = 0

                # Create object
                if object_type == "S":
                    obj = create_slider(
                        x, y, time,
                        end_x, end_y, end_time,
                        is_new_combo, combo_number, combo_color_index
                    )

                else:
                    obj = create_circle(
                        x, y, time,
                        is_new_combo, combo_number, combo_color_index
                    )

                map_objects.append(obj)

            except (ValueError, IndexError, TypeError) as error:
                raise ValueError(
                    f"Beatmap error on line {line_number}: {error}"
                ) from error

    return {
        "objects": sorted(map_objects, key=lambda obj: obj["time"]),
        "circle_radius": circle_radius,
        "approach_time": approach_time,
        "hit_window": hit_window
    }