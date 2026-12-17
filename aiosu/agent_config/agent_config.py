import json
import math

from pathlib import Path


AIM_STYLES = {"snap", "flow", "balanced"}
TAP_STYLES = {"single", "alternate", "adaptive"}


def _check_keys(data, expected, section):
    if not isinstance(data, dict):
        raise ValueError(f"{section} must be a JSON object.")

    missing = expected - data.keys()
    unknown = data.keys() - expected

    if missing:
        raise ValueError(
            f"{section}: missing fields: {sorted(missing)}"
        )

    if unknown:
        raise ValueError(
            f"{section}: unknown fields: {sorted(unknown)}"
        )


def _check_number(value, name, minimum=None, maximum=None):
    # bool is technically a subclass of int in Python.
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a number.")

    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite.")

    if minimum is not None and value < minimum:
        raise ValueError(f"{name} must be at least {minimum}.")

    if maximum is not None and value > maximum:
        raise ValueError(f"{name} must be at most {maximum}.")


def validate_agent_config(config):
    if not isinstance(config, dict):
        raise ValueError("Agent configuration must be a JSON object.")

    _check_keys(
        config,
        {"version", "name", "movement", "tapping"},
        "Agent config"
    )

    # Version
    if type(config["version"]) is not int or config["version"] != 1:
        raise ValueError("Unsupported agent config version.")

    # Name
    if not isinstance(config["name"], str) or not config["name"].strip():
        raise ValueError("Agent name must be a non-empty string.")

    # Movement
    movement = config["movement"]

    _check_keys(
        movement,
        {
            "aim_style",
            "max_cursor_speed",
            "max_acceleration",
            "max_jerk",
            "turn_preference",
            "cursor_activity"
        },
        "Movement"
    )

    if movement["aim_style"] not in AIM_STYLES:
        raise ValueError(
            f"Invalid aim_style: {movement['aim_style']}"
        )

    _check_number(
        movement["max_cursor_speed"],
        "max_cursor_speed",
        minimum=1
    )

    _check_number(
        movement["max_acceleration"],
        "max_acceleration",
        minimum=1
    )

    _check_number(
        movement["max_jerk"],
        "max_jerk",
        minimum=1
    )

    _check_number(
        movement["turn_preference"],
        "turn_preference",
        minimum=-1,
        maximum=1
    )

    _check_number(
        movement["cursor_activity"],
        "cursor_activity",
        minimum=0,
        maximum=1
    )

    # Tapping
    tapping = config["tapping"]
    # Optional newer field (older agent.json copies lack it): hard press-rate
    # limit enforced by the environment, 0 = unlimited.
    tapping.setdefault("limit_kps", 0.0)

    _check_keys(
        tapping,
        {
            "style",
            "max_kps",
            "alternation_preference",
            "limit_kps"
        },
        "Tapping"
    )

    if tapping["style"] not in TAP_STYLES:
        raise ValueError(
            f"Invalid tapping style: {tapping['style']}"
        )

    _check_number(tapping["limit_kps"], "limit_kps", minimum=0, maximum=60)

    _check_number(
        tapping["max_kps"],
        "max_kps",
        minimum=0.1
    )

    _check_number(
        tapping["alternation_preference"],
        "alternation_preference",
        minimum=0,
        maximum=1
    )

    return True


def load_agent_config(path):
    path = Path(path)

    if not path.exists():
        raise FileNotFoundError(
            f"Agent config not found: {path}"
        )

    with path.open("r", encoding="utf-8") as file:
        config = json.load(file)

    validate_agent_config(config)

    return config