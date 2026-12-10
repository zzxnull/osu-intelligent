from pathlib import Path

from analysis.movement_analyzer import MovementAnalyzer
from agent_config.agent_config import load_agent_config


ROOT_DIR = Path(__file__).resolve().parent

AGENT_CONFIG_PATH = (
    ROOT_DIR / "agents" / "configs" / "default.json"
)


def print_results(analyzer):

    metrics = analyzer.get_metrics()
    raw = analyzer.get_raw_data()

    print("\nNormalized metrics:")

    for name, value in metrics.items():
        print(f"  {name:<24} {value:.4f}")

    print("\nRaw measurements:")

    for name, value in raw.items():
        print(f"  {name:<24} {value:.2f}")

    # Every normalized metric must be between 0 and 1.
    for name, value in metrics.items():
        assert 0.0 <= value <= 1.0, (
            f"{name} is outside the expected range: {value}"
        )


def main():

    # --------------------------------------------------
    # CONFIGURATION
    # --------------------------------------------------

    config = load_agent_config(AGENT_CONFIG_PATH)

    movement_config = config["movement"]
    tapping_config = config["tapping"]

    analyzer = MovementAnalyzer(
        max_cursor_speed=movement_config["max_cursor_speed"],
        max_acceleration=movement_config["max_acceleration"],
        max_jerk=movement_config["max_jerk"],
        max_kps=tapping_config["max_kps"]
    )

    # --------------------------------------------------
    # TEST 1: SMOOTH MOVEMENT
    # --------------------------------------------------

    print("TEST 1: Smooth cursor movement")

    # Move horizontally at a constant speed.
    # 1 unit every 10ms = 100 units/sec.

    for i in range(101):

        current_time = i * 10

        position = (
            float(i),
            192.0
        )

        target_position = position

        analyzer.update(
            position=position,
            current_time=current_time,
            target_position=target_position
        )

    print_results(analyzer)

    metrics = analyzer.get_metrics()

    assert metrics["aim_precision"] > 0.99
    assert metrics["movement_smoothness"] > 0.95

    # --------------------------------------------------
    # TEST 2: INACCURATE AIM
    # --------------------------------------------------

    print("\n" + "=" * 45)
    print("TEST 2: Inaccurate cursor positioning")

    analyzer.reset()

    for i in range(101):

        current_time = i * 10

        position = (
            float(i),
            192.0
        )

        target_position = (
            float(i),
            256.0
        )

        analyzer.update(
            position=position,
            current_time=current_time,
            target_position=target_position
        )

    print_results(analyzer)

    assert analyzer.get_metrics()["aim_precision"] < 0.2

    # --------------------------------------------------
    # TEST 3: TAPPING
    # --------------------------------------------------

    print("\n" + "=" * 45)
    print("TEST 3: Alternating tapping")

    analyzer.reset()

    # Establish a one-second observation period.
    for i in range(101):

        analyzer.update(
            position=(256.0, 192.0),
            current_time=i * 10
        )

    events = []

    # Ten presses, alternating Z and X, every 100ms.
    for i in range(10):

        key = "z" if i % 2 == 0 else "x"
        timestamp = (i + 1) * 100

        events.append({
            "type": "key_press",
            "key": key,
            "time": timestamp
        })

        events.append({
            "type": "key_release",
            "key": key,
            "time": timestamp + 50
        })

    analyzer.process_events(events)

    print_results(analyzer)

    metrics = analyzer.get_metrics()
    raw = analyzer.get_raw_data()

    assert raw["key_presses"] == 10
    assert raw["key_releases"] == 10
    assert metrics["alternation_ratio"] == 1.0
    assert metrics["tapping_efficiency"] > 0.95

    # --------------------------------------------------
    # TEST 4: NON-ALTERNATING TAPPING
    # --------------------------------------------------

    print("\n" + "=" * 45)
    print("TEST 4: Single-key tapping")

    analyzer.reset()

    for i in range(101):

        analyzer.update(
            position=(256.0, 192.0),
            current_time=i * 10
        )

    events = []

    for i in range(10):

        events.append({
            "type": "key_press",
            "key": "z",
            "time": (i + 1) * 100
        })

    analyzer.process_events(events)

    print_results(analyzer)

    assert analyzer.get_metrics()["alternation_ratio"] == 0.0

    # --------------------------------------------------
    # FINISHED
    # --------------------------------------------------

    print("\nAll movement analysis tests passed!")


if __name__ == "__main__":
    main()