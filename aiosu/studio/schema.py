"""
Parameter schema for the studio.

One line per parameter; the UI builds its panels from this list.

    live    : can change while training runs (applied at the next rollout)
    restart : needs a new run / fork (changes shapes, workers or timing)
"""
from dataclasses import dataclass, field


@dataclass
class Param:
    key: str                 # dotted path, first part = root ("reward" or cfg section)
    label: str
    group: str
    kind: str                # float | int | bool | choice
    lo: float = 0.0
    hi: float = 1.0
    step: float = 0.01
    log: bool = False
    live: bool = True
    tip: str = ""
    choices: tuple = ()
    default: object = None
    path: tuple = field(default=None)   # override: location inside its root

    @property
    def root(self):
        head = self.key.split(".")[0]
        return head if head in ("reward", "agent") else "cfg"

    @property
    def parts(self):
        if self.path is not None:
            return self.path
        parts = self.key.split(".")
        return tuple(parts) if self.root == "cfg" else tuple(parts[1:])


def _w(obj, label, tip):
    return Param(f"reward.objectives.{obj}.weight", label, "Reward", "float",
                 0.0, 3.0, 0.05, tip=tip, default=1.0)


PARAMS = [
    # ---------------- reward ----------------
    _w("hit_quality", "Hit quality", "+1 for a 300, less for 100/50, -1 for a miss"),
    _w("timing_precision", "Timing precision", "Reward for pressing close to the exact time"),
    _w("combo", "Combo", "Bonus for keeping the combo"),
    _w("slider_tracking", "Slider tracking", "Reward when a slider is completed / broken"),
    _w("slider_follow", "Slider follow (per step)", "Per-step reward for staying on the slider ball"),
    _w("aim_precision", "Aim progress (per step)", "Per-step reward for moving toward the next note"),
    _w("tapping_efficiency", "Tapping penalties", "Scales ghost-click and idle-hold penalties"),
    Param("reward.aim_progress_scale", "Aim progress scale", "Reward", "float", 0, 0.2, 0.005,
          tip="Size of the per-step aim reward", default=0.05),
    Param("reward.slider_follow_scale", "Slider follow scale", "Reward", "float", 0, 0.1, 0.002,
          default=0.02),
    Param("reward.ghost_click_penalty", "Ghost click penalty", "Reward", "float", 0, 0.5, 0.01,
          tip="Cost of a key press when no note is due (standard / autopilot)", default=0.05),
    Param("reward.idle_hold_penalty", "Idle hold penalty", "Reward", "float", 0, 0.1, 0.002,
          tip="Per-step cost of holding a key with nothing to hold it for", default=0.0),
    Param("reward.timing_scale_ms", "Timing scale (ms)", "Reward", "float", 20, 200, 5,
          tip="How fast the timing reward falls off", default=100.0),

    # ---------------- style ----------------
    Param("reward.curve_weight", "Curve style strength", "Style", "float", 0, 0.5, 0.01,
          tip="0 = off. Pays the agent for moving at the angle below in SLOW sections only "
              "(gap between notes > 350 ms, no slider). Streams are never affected.", default=0.0),
    Param("reward.curve_angle", "Curve angle (deg)", "Style", "float", -90, 90, 5,
          tip="Angle between movement and the straight line to the note. 0 = straight, "
              "+ bows right, - bows left", default=0.0),
    Param("reward.curve_range", "Curve tolerance (+-deg)", "Style", "float", 5, 60, 5,
          tip="No penalty inside angle +- tolerance", default=20.0),

    # ---------------- abilities ----------------
    Param("agent.movement.max_cursor_speed", "Max cursor speed (px/s)", "Abilities", "float",
          500, 6000, 100, tip="Small live changes are fine; for big ones fork a snapshot "
          "so the agent can re-adapt", default=2500.0),
    Param("agent.movement.max_acceleration", "Max acceleration (px/s²)", "Abilities", "float",
          5000, 100000, 1000, log=True, tip="Lower = heavier, floatier cursor", default=30000.0),
    Param("agent.tapping.limit_kps", "Tap rate limit (presses/s, 0 = off)", "Abilities", "float",
          0, 20, 1, tip="Presses faster than this are ignored. Applies to training: a model must be trained with it (fork a snapshot)", default=0.0),

    # ---------------- learning ----------------
    Param("ppo.learning_rate", "Learning rate", "Learning", "float", 1e-5, 1e-3, 0, log=True,
          tip="Lower = steadier, slower", default=3e-4),
    Param("train.lr_decay", "Linear LR decay", "Learning", "bool", tip="Decay LR over this session",
          default=True),
    Param("ppo.clip_range", "Clip range", "Learning", "float", 0.05, 0.4, 0.01,
          tip="Smaller = smaller policy updates", default=0.2),
    Param("ppo.ent_coef", "Entropy bonus", "Learning", "float", 0, 0.02, 0.001,
          tip="Exploration pressure. Keep ~0 for continuous control", default=0.0),
    Param("ppo.n_epochs", "Epochs / update", "Learning", "int", 1, 20, 1, default=10),
    Param("ppo.gamma", "Gamma", "Learning", "float", 0.9, 0.999, 0.001,
          tip="Discount: 1/(1-gamma) steps of look-ahead", default=0.99),
    Param("ppo.gae_lambda", "GAE lambda", "Learning", "float", 0.8, 0.99, 0.01, default=0.95),
    Param("train.total_timesteps", "Session length (steps)", "Learning", "int", 20000, 20000000,
          0, log=True, tip="Steps to run in this session (editable live)",
          default=500000, path=("total_timesteps",)),

    # ---------------- maps ----------------
    Param("maps.autoplay.min_difficulty", "Min stars", "Maps", "float", 0, 10, 0.1, default=0.0),
    Param("maps.autoplay.max_difficulty", "Max stars", "Maps", "float", 0.5, 10, 0.1,
          tip="Difficulty ceiling (after speed and mods)", default=3.0),
    Param("maps.autoplay.min_speed", "Min speed", "Maps", "float", 0.5, 2.0, 0.05, default=1.0),
    Param("maps.autoplay.max_speed", "Max speed", "Maps", "float", 0.5, 2.0, 0.05, default=1.0),
    Param("maps.autoplay.allow_ez", "Allow EZ", "Maps", "bool", default=True),
    Param("maps.autoplay.allow_nm", "Allow NM", "Maps", "bool", default=True),
    Param("maps.autoplay.allow_hr", "Allow HR", "Maps", "bool", default=True),
    Param("maps.autoplay.allow_hd", "Allow HD", "Maps", "bool", default=True),
    Param("env.episode_seconds", "Episode length (s)", "Maps", "float", 5, 120, 1,
          tip="Random window per episode, 0 = whole map", default=30.0),

    # ---------------- curriculum ----------------
    Param("curriculum.enabled", "Auto-curriculum", "Curriculum", "bool",
          tip="Raise the star cap when recent TRAINING accuracy is high (checked every rollout, "
              "needs 40+ episodes since the last raise). Min stars follows at half speed.",
          default=False),
    Param("curriculum.threshold", "Accuracy needed (%, training)", "Curriculum", "float", 50, 100, 1,
          tip="Mean accuracy of the recent training episodes (stochastic policy: a bit below the "
              "held-out number)", default=88.0),
    Param("curriculum.step", "Stars per raise", "Curriculum", "float", 0.1, 1.0, 0.1, default=0.3),
    Param("curriculum.cap", "Star cap", "Curriculum", "float", 1, 10, 0.1, default=6.0),

    # ---------------- housekeeping ----------------
    Param("viewport.publish_every", "Viewport update (rollouts)", "Housekeeping", "int", 0, 20, 1,
          tip="How often the live policy is saved for the viewport. 0 = off (fastest)", default=2),
    Param("snapshots.auto_every", "Auto snapshot (steps)", "Housekeeping", "int", 0, 1000000, 10000,
          tip="0 = off", default=100000),
    Param("snapshots.keep_last", "Keep last auto snapshots", "Housekeeping", "int", 1, 30, 1,
          default=5),
    Param("eval.frequency", "Held-out eval (steps)", "Housekeeping", "int", 0, 500000, 10000,
          tip="0 = off", default=50000),

    # ---------------- restart-only (new run / fork) ----------------
    Param("simulation_rate", "Tick rate (tps)", "Run setup", "choice", live=False,
          choices=(30, 60, 90, 120, 144), default=60,
          tip="Policies only play well at the tick rate they trained at"),
    Param("n_envs", "Parallel envs", "Run setup", "choice", live=False,
          choices=(1, 2, 3, 4, 6, 8), default=4),
    Param("env.training_mode", "Agent controls", "Run setup", "choice", live=False,
          choices=("relax", "standard", "autopilot"), default="relax",
          tip="relax = aim only, autopilot = clicks only, standard = both"),
]

BY_KEY = {p.key: p for p in PARAMS}
LIVE = [p for p in PARAMS if p.live]
GROUPS = []
for _p in PARAMS:
    if _p.group not in GROUPS:
        GROUPS.append(_p.group)


def get_path(root, parts, default=None):
    node = root
    for part in parts:
        if not isinstance(node, dict) or part not in node:
            return default
        node = node[part]
    return node


def set_path(root, parts, value):
    node = root
    for part in parts[:-1]:
        node = node.setdefault(part, {})
    node[parts[-1]] = value


def read_values(cfg, reward_cfg, agent_cfg=None, only_live=True):
    """Effective values of all parameters from a cfg + reward json + agent json."""
    out = {}
    roots = {"reward": reward_cfg, "agent": agent_cfg or {}, "cfg": cfg}
    for p in (LIVE if only_live else PARAMS):
        root = roots[p.root]
        out[p.key] = get_path(root, p.parts, p.default)
    return out


def coerce(param, value):
    if param.kind == "bool":
        return bool(value)
    if param.kind == "int":
        return int(round(float(value)))
    if param.kind == "float":
        return float(value)
    return value
