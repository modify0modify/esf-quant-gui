"""ESF Quant System — Graphical User Interface.

Entry point. Launches the PyQt6 application.
"""
import sys
import os

# Add the original source directory to sys.path so we can import config, data, etc.
ORIGINAL_SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           "..", "Downloads", "The code itself-20261214T031846Z-1-001", "The code itself")
sys.path.insert(0, ORIGINAL_SRC)

from gui.app import run


if __name__ == "__main__":
    run()
