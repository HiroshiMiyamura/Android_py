"""Sudoku core logic — generator, solver, game state."""

try:
    from .generator import generate, generate_with_label
    from .solver import solve, solve_n, logical_singles
except ImportError:
    from generator import generate, generate_with_label
    from solver import solve, solve_n, logical_singles

__all__ = ["generate", "generate_with_label", "solve", "solve_n", "logical_singles"]
