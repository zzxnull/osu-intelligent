import math

# STAR RATING
from config.settings import DIFFICULTY_GAMMA ,STAR_MULTIPLIER, STAR_KNEE, STAR_HIGH_EXP, HIDDEN_MULTIPLIER
from config.settings import SECTION_MS, PEAK_DECAY, MIN_DT
from config.settings import PRECISION_SIZE, PRECISION_GAMMA
from config.settings import ANGLE_TOLERANCE, ANGLE_BONUS
from config.settings import AIM_SCALE, AIM_TAU, AIM_WEIGHT
from config.settings import SPACING_BONUS, STREAM_DT, STREAM_BONUS, STREAM_CAP
from config.settings import SPEED_TAU, SPEED_FLOOR, SPEED_EXP, SPEED_SCALE, SPEED_WEIGHT
from config.settings import SYNERGY

# PP RATING
from config.settings import PP_BASE_MULTIPLIER, PP_DIFFICULTY_EXPONENT
from config.settings import PP_LENGTH_BASE, PP_LENGTH_WEIGHT, PP_LENGTH_REFERENCE, PP_LENGTH_EXPONENT, PP_LENGTH_MIN, PP_LENGTH_MAX
from config.settings import PP_OD_BASE, PP_OD_SCALE
from config.settings import PP_ACCURACY_BASE_EXPONENT, PP_ACCURACY_OD_WEIGHT, PP_ACCURACY_LENGTH_WEIGHT
from config.settings import PP_COMBO_EXPONENT

def calculate_delta(previousNote, note):
    dx = note[0] - previousNote[0]
    dy = note[1] - previousNote[1]
    dt = note[2] - previousNote[2]

    return dx, dy, dt

def _ema(strain, value, dt, tau):
    """Time-aware exponential moving average (steady state == value)."""
    alpha = 1.0 - math.exp(-dt / tau)
    return strain + (value - strain) * alpha


def _weighted_peaks(peaks):
    """Sort section peaks descending and weight them, hardest sections count most."""
    if not peaks:
        return 0.0
    peaks = sorted(peaks, reverse=True)
    total = sum(p * (PEAK_DECAY ** i) for i, p in enumerate(peaks))
    return total * (1.0 - PEAK_DECAY)  # normalize: sum of weights -> 1 for long maps


def _compress(d, mult):
    sr = STAR_MULTIPLIER * mult * d ** DIFFICULTY_GAMMA
    if sr <= STAR_KNEE:
        return sr
    return STAR_KNEE * (sr / STAR_KNEE) ** STAR_HIGH_EXP


def calculate_difficulty(filename, circleRadius, speedModifier, hiddenModifier):
    notes = []

    with open(filename, "r") as file:
        for line in file:
            line = line.strip()

            if not line or line.startswith("#") or line.startswith(":"):
                continue

            parts = line.split(",")

            try:
                if parts[0] == "C" and len(parts) >= 4:
                    # Circle: C,x,y,time,new_combo
                    x = float(parts[1])
                    y = float(parts[2])
                    t = float(parts[3]) / speedModifier

                    notes.append((x, y, t))

                elif parts[0] == "S" and len(parts) >= 7:
                    # Slider: S,x,y,start,end_x,end_y,end_time,new_combo
                    x = float(parts[1])
                    y = float(parts[2])
                    start_time = float(parts[3]) / speedModifier

                    end_x = float(parts[4])
                    end_y = float(parts[5])
                    end_time = float(parts[6]) / speedModifier

                    # Slider head and endpoint both contribute to difficulty
                    notes.append((x, y, start_time))
                    notes.append((end_x, end_y, end_time))

            except (ValueError, IndexError):
                continue

    # Ensure notes are processed chronologically
    notes.sort(key=lambda note: note[2])

    if len(notes) < 2:
        return 0.0

    # ---------- Aim: Set precision ----------
    precision_multiplier = (PRECISION_SIZE ** 2 / circleRadius ** 2) ** PRECISION_GAMMA
    stream_len = 0

    aim_strain = 0.0
    speed_strain = 0.0
    prev_vec = None

    aim_peaks = {}    # section index -> peak aim strain
    speed_peaks = {}  # section index -> peak speed strain

    for i in range(1, len(notes)):
        px, py, pt = notes[i - 1]
        x, y, t = notes[i]

        dx, dy = x - px, y - py
        dt = t - pt
        if dt <= 0:
            continue

        dt_eff = max(dt, MIN_DT)

        raw_distance = math.hypot(dx, dy)
        distance = max(raw_distance - 1.6 * circleRadius, 0.0)

        # Spacing relative to circle size (0..1), so CS matters
        spacing = min(distance / (3.0 * circleRadius), 1.0)

        # ---------- Aim: velocity-based ----------
        velocity = distance / dt_eff  # px/ms
        aim_value = velocity * AIM_SCALE * precision_multiplier

        # Direction change bonus (0 = straight line, 1 = full reversal)
        if prev_vec is not None and raw_distance > 0:
            pvx, pvy = prev_vec
            pmag = math.hypot(pvx, pvy)
            if pmag > 0:
                cos_a = (pvx * dx + pvy * dy) / (pmag * raw_distance)
                cos_a = max(-1.0, min(1.0, cos_a))
                # Maximum bonus at 90 degrees
                angle = math.degrees(math.acos(cos_a))
                angle_difficulty = math.exp(-((angle - 90) / ANGLE_TOLERANCE) ** 2)
                aim_value *= 1.0 + ANGLE_BONUS * angle_difficulty * spacing
        prev_vec = (dx, dy)

        # ---------- Speed: superlinear rate above a floor, scaled by spacing ----------
        rate = 1000.0 / dt_eff
        speed_value = max(rate - SPEED_FLOOR, 0.0) ** SPEED_EXP * SPEED_SCALE
        speed_value *= 1.0 + SPACING_BONUS * spacing

        # Stream length bonus: sustained fast notes get harder the longer they go
        if dt <= STREAM_DT:
            stream_len += 1
        else:
            stream_len = 0
        speed_value *= 1.0 + min(stream_len * STREAM_BONUS, STREAM_CAP)

        # ---------- Strain accumulation ----------
        aim_strain = _ema(aim_strain, aim_value, dt_eff, AIM_TAU)
        speed_strain = _ema(speed_strain, speed_value, dt_eff, SPEED_TAU)

        section = int(t // SECTION_MS)
        aim_peaks[section] = max(aim_peaks.get(section, 0.0), aim_strain)
        speed_peaks[section] = max(speed_peaks.get(section, 0.0), speed_strain)

    if not aim_peaks:
        return 0.0

    aim_rating = _weighted_peaks(list(aim_peaks.values()))
    speed_rating = _weighted_peaks(list(speed_peaks.values()))

    difficulty = (
        AIM_WEIGHT * aim_rating
        + SPEED_WEIGHT * speed_rating
        + SYNERGY * min(aim_rating, speed_rating)
    )

    multiplier = 1
    if hiddenModifier: multiplier *= HIDDEN_MULTIPLIER

    sr = _compress(difficulty, multiplier)

    return sr

# cs is already implemented in difficulty
def calculate_pp(game_state, difficulty, accuracy, length, od, forceFullCombo):
    speed_modifier = game_state.settings["speed_modifier"]

    if forceFullCombo:
        max_combo = length
    else:
        max_combo = game_state.max_combo

    if length <= 0:
        return 0.0

    # Clamp inputs
    accuracy = max(0.0, min(1.0, accuracy / 100))

    combo_ratio = max(0.0, min(1.0, max_combo / length))

    # 1. Base difficulty
    base = PP_BASE_MULTIPLIER * (difficulty ** PP_DIFFICULTY_EXPONENT)

    # 2. Length bonus
    length_bonus = PP_LENGTH_BASE + PP_LENGTH_WEIGHT * (
        (length / PP_LENGTH_REFERENCE) ** PP_LENGTH_EXPONENT
    )

    length_bonus = max(PP_LENGTH_MIN, min(PP_LENGTH_MAX, length_bonus))

    # 3. Effective OD
    effective_od = (
        PP_OD_BASE - (PP_OD_BASE - PP_OD_SCALE * od) / speed_modifier
    ) / PP_OD_SCALE

    # 4. Accuracy
    accuracy_exponent = (
        PP_ACCURACY_BASE_EXPONENT
        + PP_ACCURACY_OD_WEIGHT * effective_od
        + PP_ACCURACY_LENGTH_WEIGHT * math.log1p(length / PP_LENGTH_REFERENCE)
    )

    accuracy_multiplier = accuracy ** accuracy_exponent

    # 5. Combo
    combo_multiplier = combo_ratio ** PP_COMBO_EXPONENT

    # Final PP
    return base * length_bonus * accuracy_multiplier * combo_multiplier