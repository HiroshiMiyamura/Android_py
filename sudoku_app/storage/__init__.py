"""Sudoku storage module."""

try:
    from .save_manager import SaveManager
except ImportError:
    from save_manager import SaveManager

__all__ = ["SaveManager"]
