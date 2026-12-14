from pathlib import Path

from rewards.reward_manager import RewardManager


ROOT_DIR = Path(__file__).resolve().parent

CONFIG_PATH = ROOT_DIR / "rewards" / "default.json"


def main():

    print("Loading reward profile...\n")

    manager = RewardManager.from_file(CONFIG_PATH)

    print(f"Profile: {manager.config['name']}")

    # --------------------------------------------------
    # TEST 1: CIRCLE HIT
    # --------------------------------------------------

    print("\nTEST 1: Circle hit")

    events = [
        {
            "type": "circle_hit",
            "object_index": 0,
            "result": 300,
            "timing_error": 5.0,
            "time": 1000
        }
    ]

    reward, breakdown = manager.calculate(events)

    print(f"Reward: {reward:.4f}")
    print("Breakdown:", breakdown)

    assert reward > 0

    # --------------------------------------------------
    # TEST 2: MISS
    # --------------------------------------------------

    print("\nTEST 2: Object miss")

    manager.reset()

    events = [
        {
            "type": "object_miss",
            "object_index": 1,
            "object_type": "circle",
            "time": 2000
        }
    ]

    reward, breakdown = manager.calculate(events)

    print(f"Reward: {reward:.4f}")
    print("Breakdown:", breakdown)

    assert breakdown["hit_quality"] < 0

    # --------------------------------------------------
    # TEST 3: COMBO
    # --------------------------------------------------

    print("\nTEST 3: Combo")

    manager.reset()

    events = [
        {
            "type": "circle_hit",
            "result": 300,
            "timing_error": 0
        }
        for _ in range(10)
    ]

    reward, breakdown = manager.calculate(events)

    print(f"Reward: {reward:.4f}")
    print(f"Final combo: {manager.combo}")
    print("Combo reward:", breakdown["combo"])

    assert manager.combo == 10
    assert breakdown["combo"] > 0

    # --------------------------------------------------
    # TEST 4: SLIDER
    # --------------------------------------------------

    print("\nTEST 4: Slider")

    manager.reset()

    events = [
        {
            "type": "slider_start",
            "result": 300,
            "timing_error": 3
        },
        {
            "type": "slider_complete",
            "tracking_quality": 0.95
        }
    ]

    reward, breakdown = manager.calculate(events)

    print(f"Reward: {reward:.4f}")
    print("Slider reward:", breakdown["slider_tracking"])

    assert breakdown["slider_tracking"] > 0

    # --------------------------------------------------
    # TEST 5: SLIDER BREAK
    # --------------------------------------------------

    print("\nTEST 5: Slider break")

    manager.reset()

    events = [
        {
            "type": "slider_start",
            "result": 300,
            "timing_error": 5
        },
        {
            "type": "slider_break",
            "tracking_quality": 0.4
        }
    ]

    reward, breakdown = manager.calculate(events)

    print(f"Reward: {reward:.4f}")
    print("Slider reward:", breakdown["slider_tracking"])

    assert breakdown["slider_tracking"] < 0
    assert manager.combo == 0

    # --------------------------------------------------
    # TEST 6: EXTERNAL METRICS
    # --------------------------------------------------

    print("\nTEST 6: External metrics")

    manager.reset()

    # Enable metrics for this test.
    manager.config["objectives"]["aim_precision"]["enabled"] = True
    manager.config["objectives"]["movement_smoothness"]["enabled"] = True

    metrics = {
        "aim_precision": 0.9,
        "movement_smoothness": 0.8
    }

    reward, breakdown = manager.calculate([], metrics)

    print(f"Reward: {reward:.4f}")
    print("Metric rewards:", {
        "aim_precision": breakdown["aim_precision"],
        "movement_smoothness": breakdown["movement_smoothness"]
    })

    assert breakdown["aim_precision"] > 0
    assert breakdown["movement_smoothness"] > 0

    # --------------------------------------------------
    # FINISHED
    # --------------------------------------------------

    print("\nAll reward tests passed!")


if __name__ == "__main__":
    main()