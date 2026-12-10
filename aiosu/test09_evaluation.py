import argparse
import math
import sys
import time

from pathlib import Path

from stable_baselines3 import PPO

# --------------------------------------------------
# PATHS
# --------------------------------------------------

AI_DIR = Path(__file__).resolve().parent
ROOT_DIR = AI_DIR.parent
OSUPY_DIR = ROOT_DIR / "osupy"

sys.path.insert(0, str(AI_DIR))
sys.path.insert(0, str(OSUPY_DIR))

# --------------------------------------------------
# PROJECT IMPORTS
# --------------------------------------------------

from core.game import Game
from core.beatmap import load_beatmap

from environment.osupy_adapter import OsuPyAdapter
from environment.osupy_env import OsuPyEnv

from rewards.reward_manager import RewardManager


# --------------------------------------------------
# DEFAULT RUN
# --------------------------------------------------

DEFAULT_RUN = AI_DIR / "runs" / "baseline_20261210_162713"

SIMULATION_RATE = 120


# --------------------------------------------------
# METRICS
# --------------------------------------------------

class EvaluationMetrics:

    def __init__(self):

        self.steps = 0
        self.total_reward = 0.0

        self.circle_hits = 0
        self.judgements = {
            300: 0,
            100: 0,
            50: 0
        }

        self.misses = 0

        self.slider_completions = 0
        self.slider_breaks = 0

        self.timing_errors = []

        self.total_movement = 0.0
        self.movement_samples = 0
        self.previous_position = None

        self.max_combo = 0

        self.key_presses = 0
        self.key_releases = 0

    def process(self, events, game, action, reward):

        self.steps += 1
        self.total_reward += reward

        # ------------------------------------------
        # GAMEPLAY EVENTS
        # ------------------------------------------

        for event in events:

            event_type = event.get("type")

            if event_type == "circle_hit":

                self.circle_hits += 1

                result = event.get("result")

                if result in self.judgements:
                    self.judgements[result] += 1

                timing_error = event.get("timing_error")

                if timing_error is not None:
                    self.timing_errors.append(
                        abs(float(timing_error))
                    )

            elif event_type == "slider_start":

                timing_error = event.get("timing_error")

                if timing_error is not None:
                    self.timing_errors.append(
                        abs(float(timing_error))
                    )

            elif event_type == "slider_complete":

                self.slider_completions += 1

            elif event_type == "slider_break":

                self.slider_breaks += 1

            elif event_type == "object_miss":

                self.misses += 1

            elif event_type == "key_press":

                self.key_presses += 1

            elif event_type == "key_release":

                self.key_releases += 1

        # ------------------------------------------
        # COMBO
        # ------------------------------------------

        combo = getattr(
            game.game_state,
            "combo",
            0
        )

        self.max_combo = max(
            self.max_combo,
            combo
        )

        # ------------------------------------------
        # CURSOR MOVEMENT
        # ------------------------------------------
        x = (float(action[0]) + 1.0) * 0.5 * 512
        y = (float(action[1]) + 1.0) * 0.5 * 384

        position = (x, y)

        if self.previous_position is not None:

            dx = position[0] - self.previous_position[0]
            dy = position[1] - self.previous_position[1]

            distance = math.sqrt(dx * dx + dy * dy)

            self.total_movement += distance
            self.movement_samples += 1

        self.previous_position = position

    # --------------------------------------------------
    # SUMMARY
    # --------------------------------------------------

    def print_summary(self, elapsed_time):

        total_objects = (
            self.circle_hits
            + self.slider_completions
            + self.misses
            + self.slider_breaks
        )

        successful_objects = (
            self.circle_hits
            + self.slider_completions
        )

        hit_rate = (
            successful_objects / total_objects * 100
            if total_objects > 0
            else 0
        )

        total_judgements = sum(self.judgements.values())

        judgement_quality = (
            (
                self.judgements[300]
                + self.judgements[100] / 3
                + self.judgements[50] / 6
            )
            / total_judgements * 100
            if total_judgements > 0
            else 0
        )

        total_sliders = (
            self.slider_completions
            + self.slider_breaks
        )

        slider_rate = (
            self.slider_completions / total_sliders * 100
            if total_sliders > 0
            else 0
        )

        average_timing = (
            sum(self.timing_errors) / len(self.timing_errors)
            if self.timing_errors
            else 0
        )

        average_movement = (
            self.total_movement / self.movement_samples
            if self.movement_samples
            else 0
        )

        print("\n========================================")
        print("OSU AI - EVALUATION RESULTS")
        print("========================================")

        print(f"Steps:             {self.steps:,}")
        print(f"Duration:          {elapsed_time:.2f}s")
        print(f"Episode reward:    {self.total_reward:.2f}")

        print("\n--- Gameplay ---")

        print(f"Objects resolved:  {total_objects}")
        print(f"Successful:        {successful_objects}")
        print(f"Misses:            {self.misses}")
        print(f"Hit rate:          {hit_rate:.2f}%")
        print(f"Max combo:         {self.max_combo}")

        print("\n--- Circle Judgements ---")

        print(f"300s:              {self.judgements[300]}")
        print(f"100s:              {self.judgements[100]}")
        print(f"50s:               {self.judgements[50]}")
        print(f"Judgement quality: {judgement_quality:.2f}%")

        print("\n--- Sliders ---")

        print(f"Completed:         {self.slider_completions}")
        print(f"Broken:            {self.slider_breaks}")
        print(f"Success rate:      {slider_rate:.2f}%")

        print("\n--- Movement ---")

        print(f"Avg movement/step: {average_movement:.2f}px")
        print(f"Avg timing error:  {average_timing:.2f}ms")

        print("\n--- Inputs ---")

        print(f"Key presses:       {self.key_presses}")
        print(f"Key releases:      {self.key_releases}")

        print("========================================")


# --------------------------------------------------
# MAIN
# --------------------------------------------------

def main():

    parser = argparse.ArgumentParser(
        description="Evaluate a trained osu! PPO agent."
    )

    parser.add_argument(
        "--run",
        type=str,
        default=str(DEFAULT_RUN),
        help="Path to the training run directory."
    )

    parser.add_argument(
        "--render",
        action="store_true",
        help="Show the Pygame gameplay window."
    )

    args = parser.parse_args()

    run_dir = Path(args.run)

    if not run_dir.is_absolute():
        run_dir = AI_DIR / run_dir

    model_path = run_dir / "final_model.zip"

    training_config_path = run_dir / "configs" / "training.json"
    reward_config_path = run_dir / "configs" / "reward.json"

    # ----------------------------------------------
    # VALIDATE FILES
    # ----------------------------------------------

    for path in (
        model_path,
        training_config_path,
        reward_config_path
    ):

        if not path.is_file():
            raise FileNotFoundError(path)

    # ----------------------------------------------
    # LOAD CONFIGURATION
    # ----------------------------------------------

    import json

    with open(training_config_path, "r", encoding="utf-8") as file:
        training_config = json.load(file)

    map_path = ROOT_DIR / training_config["map_path"]

    if not map_path.is_file():
        raise FileNotFoundError(map_path)

    reward_manager = RewardManager.from_file(
        reward_config_path
    )

    # ----------------------------------------------
    # LOAD MODEL
    # ----------------------------------------------

    print("Loading PPO model...")

    model = PPO.load(
        str(model_path),
        device="cpu"
    )

    # ----------------------------------------------
    # CREATE GAME
    # ----------------------------------------------

    print("Creating evaluation environment...")

    game = Game(
        enable_audio=False,
        enable_display=args.render
    )

    adapter = OsuPyAdapter()

    env = OsuPyEnv(
        game=game,
        adapter=adapter,
        simulation_rate=training_config["simulation_rate"],
        render_mode="realtime" if args.render else None,
        render_interval=1,
        training_mode="relax"
    )

    # ----------------------------------------------
    # LOAD BEATMAP
    # ----------------------------------------------

    print(f"Loading beatmap: {map_path.name}")

    map_data = load_beatmap(
        str(map_path),
        game.game_state
    )

    # ----------------------------------------------
    # RESET
    # ----------------------------------------------

    reward_manager.reset()

    obs, info = env.reset(
        options={
            "map_data": map_data,
            "map_name": "AI Evaluation"
        }
    )

    # Clear any events generated during reset.
    game.get_events()

    metrics = EvaluationMetrics()

    print("\nEvaluation started.")
    print("Rendering enabled." if args.render else "Headless evaluation.")

    start_time = time.perf_counter()

    action_min = [float("inf")] * 4
    action_max = [float("-inf")] * 4
    action_sum = [0.0] * 4

    # ----------------------------------------------
    # EVALUATION LOOP
    # ----------------------------------------------

    try:

        while True:

            action, _ = model.predict(
                obs,
                deterministic=True
            )

            for i in range(4):
                action_min[i] = min(action_min[i], float(action[i]))
                action_max[i] = max(action_max[i], float(action[i]))
                action_sum[i] += float(action[i])

            obs, _, terminated, truncated, info = env.step(action)

            events = info.get("events")

            if events is None:
                events = game.get_events()

            reward, breakdown = reward_manager.calculate(events)

            metrics.process(
                events,
                game,
                action,
                reward
            )

            if terminated or truncated:
                break

        print("\n--- Action Distribution ---")

        for i, name in enumerate(["X", "Y", "Z", "X key"]):
            print(
                f"{name}: "
                f"min={action_min[i]:.3f}, "
                f"max={action_max[i]:.3f}, "
                f"avg={action_sum[i] / metrics.steps:.3f}"
            )

    except KeyboardInterrupt:

        print("\nEvaluation interrupted.")

    finally:

        elapsed_time = time.perf_counter() - start_time

        env.close()

    # ----------------------------------------------
    # RESULTS
    # ----------------------------------------------

    metrics.print_summary(elapsed_time)


if __name__ == "__main__":
    main()