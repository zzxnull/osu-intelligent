import argparse
from core.game import Game

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--playlist", type=str, default=None)
    parser.add_argument("--settings", type=str, default=None)
    args = parser.parse_args()

    game = Game(
        playlist_name=args.playlist,
        settings_name=args.settings
    )
    game.run()