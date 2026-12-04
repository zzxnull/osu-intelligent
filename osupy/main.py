import argparse
from core.game import Game
from screens.autoplay import AUTOPLAY_DEFAULTS

if __name__ == "__main__":
    parser = argparse.ArgumentParser()

    # General
    parser.add_argument("--playlist", type=str, default=None)
    parser.add_argument("--settings", type=str, default=None)

    # Autoplay
    parser.add_argument("--autoplay", action="store_true")

    parser.add_argument(
        "--autoplay-min-od",
        type=float,
        default=AUTOPLAY_DEFAULTS["min_od"]
    )
    parser.add_argument(
        "--autoplay-max-od",
        type=float,
        default=AUTOPLAY_DEFAULTS["max_od"]
    )

    parser.add_argument(
        "--autoplay-min-stars",
        type=float,
        default=AUTOPLAY_DEFAULTS["min_difficulty"]
    )
    parser.add_argument(
        "--autoplay-max-stars",
        type=float,
        default=AUTOPLAY_DEFAULTS["max_difficulty"]
    )

    parser.add_argument(
        "--autoplay-min-length",
        type=float,
        default=AUTOPLAY_DEFAULTS["min_length"]
    )
    parser.add_argument(
        "--autoplay-max-length",
        type=float,
        default=AUTOPLAY_DEFAULTS["max_length"]
    )

    parser.add_argument(
        "--autoplay-min-speed",
        type=float,
        default=AUTOPLAY_DEFAULTS["min_speed"]
    )
    parser.add_argument(
        "--autoplay-max-speed",
        type=float,
        default=AUTOPLAY_DEFAULTS["max_speed"]
    )

    args = parser.parse_args()

    autoplay_config = {
        "min_od": args.autoplay_min_od,
        "max_od": args.autoplay_max_od,
        "min_difficulty": args.autoplay_min_stars,
        "max_difficulty": args.autoplay_max_stars,
        "min_length": args.autoplay_min_length,
        "max_length": args.autoplay_max_length,
        "min_speed": args.autoplay_min_speed,
        "max_speed": args.autoplay_max_speed,
    }

    game = Game(
        playlist_name=args.playlist,
        settings_name=args.settings,
        autoplay=args.autoplay,
        autoplay_config=autoplay_config
    )

    game.run()