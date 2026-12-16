"""Launch the aiosu studio UI:   python run_studio.py"""
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
os.chdir(HERE.parent / "osupy")   # osupy loads fonts / sounds with relative paths

from studio.app import main

if __name__ == "__main__":
    main()
