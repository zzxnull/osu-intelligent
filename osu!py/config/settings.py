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
STAR_MULTIPLIER   = 2.50   # multiplies difficulty output by constant
HIDDEN_MULTIPLIER = 1.035  # multiplies difficulty output by constant, when hidden is applied
SECTION_MS        = 400.0  # strain peak window
PEAK_DECAY        = 0.90   # weight falloff for sorted peaks
MIN_DT            = 40.0   # ms, clamp so ultra-short gaps don't explode
ANGLE_TOLERANCE   = 80.0   # How wide the rewarded angle range is
ANGLE_BONUS       = 0.35   # extra aim difficulty for wider jumps
AIM_SCALE         = 3.20   # px/ms -> aim units (200px in 200ms = 1 px/ms -> 2.0)
AIM_TAU           = 500.0  # ms, how quickly aim strain builds/fades
AIM_WEIGHT        = 0.70   # how much aim affects final rating
PRECISION_SIZE    = 36.48  # SIZE REFERENCE! 36.48px is radius for CS 4
PRECISION_GAMMA   = 0.85   # power of precision multiplier, lower values balances multiplier towards 1
SPEED_TAU         = 450.0  # ms, speed is endurance-based, so it's slower
SPEED_FLOOR       = 3.00   # notes/sec, slightly higher so slow rhythms still give ~0
SPEED_EXP         = 1.25   # superlinear: 220 BPM streams are much harder than 160 BPM
SPEED_SCALE       = 0.50   # compensates for the exponent
SPACING_BONUS     = 0.50   # spaced streams
STREAM_DT         = 125.0  # ms, a gap below this counts as a stream note (~120 BPM 1/4 and up)
STREAM_BONUS      = 0.025  # per consecutive stream note
STREAM_CAP        = 0.75   # max bonus multiplier (+100%)
SPEED_WEIGHT      = 0.30   # how much speed affects final rating
SYNERGY           = 0.15   # bonus when both aim and speed are high

# ==========================================
# PATHS
# ==========================================
BEATMAP_FOLDER = Path("beatmaps")