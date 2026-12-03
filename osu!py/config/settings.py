from pathlib import Path

# ==========================================
# WINDOW & DISPLAY SETTINGS
# ==========================================
WIDTH, HEIGHT = 768, 576
PLAY_WIDTH, PLAY_HEIGHT = 512, 384
SCALE = WIDTH / PLAY_WIDTH
FPS = 120

# ==========================================
# COLORS
# ==========================================
BG = (20, 23, 32)
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
RED = (255, 60, 60)
BLUE = (40, 120, 240)
CYAN = (40, 200, 240)
YELLOW = (255, 210, 90)
GRAY = (100, 110, 130)
DARK_GRAY = (35, 40, 55)
GREEN = (100, 220, 140)

# Standard osu! style combo colors (cycling)
COMBO_COLORS = [
    (255, 102, 170),  # Pink/Magenta
    (102, 204, 255),  # Light Blue
    (102, 255, 102),  # Light Green
    (255, 204, 102),  # Light Yellow
]

# ==========================================
# GAMEPLAY SETTINGS
# ==========================================
DEFAULT_CS = 4
DEFAULT_AR = 5
DEFAULT_OD = 5

# ==========================================
# RATING CALCULATIONS
# ==========================================

# STAR RATING
DIFFICULTY_GAMMA  = 0.425  # (difficulty ** GAMMA), nerfs rating of higher rated maps, while keeping easier maps mostly untouched
STAR_MULTIPLIER   = 2.50   # multiplies difficulty output by constant
STAR_KNEE         = 6.0    # below this, rating is unchanged
STAR_HIGH_EXP     = 1.20   # slope multiplier above the knee (effective elasticity = GAMMA * this ≈ 0.74)
HIDDEN_MULTIPLIER = 1.05   # multiplies difficulty output by constant, when hidden is applied
# ---
SECTION_MS        = 400.0  # strain peak window
PEAK_DECAY        = 0.95   # weight falloff for sorted peaks
MIN_DT            = 25.0   # ms, clamp so ultra-short gaps don't explode
# ---
PRECISION_SIZE    = 36.48  # SIZE REFERENCE! 36.48px is radius for CS 4
PRECISION_GAMMA   = 0.80   # power of precision multiplier, lower values balances multiplier towards 1
# ---
ANGLE_TOLERANCE   = 80.0   # How wide the rewarded angle range is
ANGLE_BONUS       = 0.35   # extra aim difficulty for wider jumps
# ---
AIM_SCALE         = 3.20   # px/ms -> aim units (200px in 200ms = 1 px/ms -> 2.0)
AIM_TAU           = 500.0  # ms, how quickly aim strain builds/fades
AIM_WEIGHT        = 0.80   # how much aim affects final rating
# ---
SPACING_BONUS     = 0.80   # spaced streams
STREAM_DT         = 125.0  # ms, a gap below this counts as a stream note (~120 BPM 1/4 and up)
STREAM_BONUS      = 0.025  # per consecutive stream note
STREAM_CAP        = 0.90   # max bonus multiplier (+100%)
# ---
SPEED_TAU         = 2400   # ms, speed is endurance-based, so it's slower
SPEED_FLOOR       = 3.00   # notes/sec, slightly higher so slow rhythms still give ~0
SPEED_EXP         = 1.60   # superlinear: 220 BPM streams are much harder than 160 BPM
SPEED_SCALE       = 0.40   # compensates for the exponent
SPEED_WEIGHT      = 0.20   # how much speed affects final rating
# ---
SYNERGY           = 0.50   # bonus when both aim and speed are high

# PP RATING
PP_BASE_MULTIPLIER        = 2.00   # global PP scale
PP_DIFFICULTY_EXPONENT    = 3.00   # superlinear difficulty scaling, higher difficulty maps reward disproportionately more
# ---
PP_LENGTH_BASE            = 0.8    # baseline length multiplier
PP_LENGTH_WEIGHT          = 0.2    # how much map length affects PP
PP_LENGTH_REFERENCE       = 1000   # object count reference for length scaling
PP_LENGTH_EXPONENT        = 0.4    # diminishing returns on longer maps
PP_LENGTH_MIN             = 0.80   # minimum length multiplier
PP_LENGTH_MAX             = 1.25   # maximum length multiplier
# ---
PP_OD_BASE                = 79.5   # reference OD for timing difficulty
PP_OD_SCALE               = 6      # converts OD into the internal effective OD scale
# ---
PP_ACCURACY_BASE_EXPONENT = 1.5    # base accuracy penalty exponent
PP_ACCURACY_OD_WEIGHT     = 0.035  # higher OD makes accuracy more important
PP_ACCURACY_LENGTH_WEIGHT = 0.10   # longer maps increase accuracy importance
# ---
PP_COMBO_EXPONENT         = 0.35   # combo scaling, lower values reduce the penalty for broken combos

# ==========================================
# PATHS
# ==========================================
BEATMAP_FOLDER = Path("beatmaps")