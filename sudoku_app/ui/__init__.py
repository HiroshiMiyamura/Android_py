"""Sudoku UI modules."""

try:
    from .game_screen import GameScreen
    from .widgets import SudokuBoard
except ImportError:
    from game_screen import GameScreen
    from widgets import SudokuBoard

__all__ = ["GameScreen", "SudokuBoard"]
