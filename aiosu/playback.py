"""Shared helpers for test08_play.py / test09_evaluation.py."""
import json
import sys
from pathlib import Path

AI_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(AI_DIR))

from environment.factory import ROOT_DIR, load_training_config, build_pool, build_env
from environment.map_pool import find_specs

RUNS_DIR = AI_DIR / "runs"


def resolve_run(run_arg=None):
    """Run directory: the given one, or the newest run that has a model."""
    if run_arg:
        run = Path(run_arg)
        return run if run.is_absolute() else AI_DIR / run

    candidates = sorted(
        d for d in RUNS_DIR.glob("*")
        if (d / "configs" / "resolved.json").is_file()
        and ((d / "best_model.zip").is_file() or (d / "final_model.zip").is_file())
    )
    if not candidates:
        raise FileNotFoundError(
            "No trained run found in runs/. Train first (test07_training.py)."
        )
    return candidates[-1]


def load_run(run_dir, which="best"):
    """Returns (cfg, model_path). `which` = best | final."""
    cfg = load_training_config(run_dir / "configs" / "resolved.json")

    # The run's own copies, so later edits to rewards/agents don't change it.
    cfg["agent_config"] = str((run_dir / "configs" / "agent.json").relative_to(AI_DIR))
    cfg["reward_config"] = str((run_dir / "configs" / "reward.json").relative_to(AI_DIR))

    model_path = run_dir / f"{which}_model.zip"
    if not model_path.is_file():
        fallback = run_dir / "final_model.zip"
        if not fallback.is_file():
            raise FileNotFoundError(model_path)
        print(f"{model_path.name} not found, using {fallback.name}")
        model_path = fallback
    return cfg, model_path


def add_filter_args(parser):
    parser.add_argument("--key-gate", action="store_true",
                        help="keys only act while a note is due / slider runs")
    parser.add_argument("--no-retreat", action="store_true",
                        help="cursor never moves away from the next note")


def apply_filter_args(cfg, args):
    if args.key_gate:
        cfg["env"]["key_gate"] = True
    if args.no_retreat:
        cfg["env"]["no_retreat"] = True
