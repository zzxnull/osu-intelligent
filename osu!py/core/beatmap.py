from config.settings import DEFAULT_CS, DEFAULT_AR, DEFAULT_OD, COMBO_COLORS
from core.difficulty import calculate_difficulty

def get_radius_from_cs(cs_value):
    return (54.4 - (4.48 * cs_value)) * 1.00041

def get_approach_time_from_ar(ar_value, speedModifier):
    if ar_value < 5:
        return (1200 + (120 * (5 - ar_value))) / speedModifier
    elif ar_value > 5:
        return (1200 - (150 * (ar_value - 5))) / speedModifier
    return 1200 / speedModifier

def get_hit_window_from_od(od_value, speedModifier):
    great = (79.5 - (6 * od_value)) / speedModifier
    ok = (139.5 - (8 * od_value)) / speedModifier
    meh = (199.5 - (10 * od_value)) / speedModifier
    return [great, ok, meh]

def get_difficulty(filename, speed_modifier):
    circle_radius = get_radius_from_cs(DEFAULT_CS)

    with open(filename, "r") as file:
        for line in file:
            line = line.strip()

            if not line or line.startswith("#"):
                continue

            if line.startswith(":"):
                param, value = line.split(",")
                value = float(value)

                if param == ":CS":
                    circle_radius = get_radius_from_cs(value)

    return calculate_difficulty(filename, circle_radius, speed_modifier)

def load_beatmap(filename, game_state):
    speedModifier = game_state.settings["speed_modifier"]

    circle_radius = get_radius_from_cs(DEFAULT_CS)
    approach_time = get_approach_time_from_ar(DEFAULT_AR, speedModifier)
    hit_window = get_hit_window_from_od(DEFAULT_OD, speedModifier)

    map_objects = []
    combo_color_index = 0
    combo_number = 1

    with open(filename, "r") as file:
        file.seek(0)  # Reset cursor to beginning
        for line in file:
            line = line.strip()
            if not line or line.startswith("#"):
                continue

            if line.startswith(":"):
                param, value = line.split(",")
                value = float(value)
                match param:
                    case ":CS":
                        game_state.current_map_CS = value
                        circle_radius = get_radius_from_cs(value)
                    case ":AR":
                        game_state.current_map_AR = value
                        approach_time = get_approach_time_from_ar(value, speedModifier) # Apply speed modifier
                    case ":OD":
                        game_state.current_map_OD = value
                        hit_window = get_hit_window_from_od(value, speedModifier) # Apply speed modifier
                continue

            parts = [p.strip() for p in line.split(",")]
            x = float(parts[0])
            y = float(parts[1])
            time = float(parts[2]) / speedModifier # Apply speed modifier
            
            # Optional 4th parameter: if '1', 'True', or 'NC' is provided, start a new combo
            is_new_combo = False
            if len(parts) > 3:
                is_new_combo = parts[3].lower() in ["1", "true", "nc", "yes"]

            # Handle combo transitions
            if is_new_combo and len(map_objects) > 0:
                combo_number = 1
                combo_color_index = (combo_color_index + 1) % len(COMBO_COLORS)
            elif len(map_objects) > 0:
                combo_number += 1
            else:
                # First note of the map always starts at 1, color 0
                combo_number = 1
                combo_color_index = 0

            map_objects.append({
                "x": x,
                "y": y,
                "time": time,
                "hit": False,
                "miss": False,
                "combo_number": combo_number,
                "color_index": combo_color_index
            })

    return {
        "objects": sorted(map_objects, key=lambda obj: obj["time"]),
        "circle_radius": circle_radius,
        "approach_time": approach_time,
        "hit_window": hit_window
    }