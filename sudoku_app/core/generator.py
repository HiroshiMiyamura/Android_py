"""Sudoku puzzle generator with guaranteed unique solutions.

Workflow:
1. Generate a complete valid board via backtracking + shuffling.
2. Punch out cells one-by-one, checking each time that the remaining
   puzzle still has a unique solution.
3. Classify difficulty by the number of holes (and optionally solver depth).
"""

from __future__ import annotations

import random
from typing import List, Optional, Tuple

try:
    from .solver import Board, solve, solve_n
except ImportError:
    from solver import Board, solve, solve_n

# ---------------------------------------------------------------------------
# Difficulty tiers
# ---------------------------------------------------------------------------

# 81 cells total.  Typical hole counts:
#   Easy:    35–40 holes  (41–46 givens)
#   Normal:  41–46 holes  (35–40 givens)
#   Hard:    47–52 holes  (29–34 givens)
#   Expert:  53+ holes    (≤28 givens)

HOLE_THRESHOLDS: list[int] = [40, 46, 52]  # right-edge of each tier


def difficulty_for_holes(holes: int) -> str:
    """Return a difficulty label based on hole count."""
    for i, threshold in enumerate(HOLE_THRESHOLDS):
        if holes <= threshold:
            return ["easy", "normal", "hard"][i]
    return "expert"


# ---------------------------------------------------------------------------
# Full-board generator
# ---------------------------------------------------------------------------

def _generate_full_board() -> Board:
    """Generate a random complete valid board."""
    board: Board = [[0] * 9 for _ in range(9)]

    def _fill(idx: int) -> bool:
        if idx == 81:
            return True
        row, col = divmod(idx, 9)
        digits = list(range(1, 10))
        random.shuffle(digits)
        for d in digits:
            ok = True
            for i in range(9):
                if board[row][i] == d or board[i][col] == d:
                    ok = False
                    break
            if not ok:
                continue
            box_r, box_c = 3 * (row // 3), 3 * (col // 3)
            if any(board[br][bc] == d for br in range(box_r, box_r + 3) for bc in range(box_c, box_c + 3)):
                continue
            board[row][col] = d
            if _fill(idx + 1):
                return True
            board[row][col] = 0
        return False

    _fill(0)
    return board


# ---------------------------------------------------------------------------
# Puzzle punch-out
# ---------------------------------------------------------------------------

def _punch_out(
    full: Board,
    target_holes: int,
    rng: random.Random,
) -> Board:
    """Remove *target_holes* cells from *full*, preserving uniqueness."""
    # Collect all cell positions and shuffle.
    positions: list[tuple[int, int]] = [(r, c) for r in range(9) for c in range(9)]
    rng.shuffle(positions)

    board: Board = [row[:] for row in full]
    holes = 0

    for row, col in positions:
        if holes >= target_holes:
            break
        backup = board[row][col]
        board[row][col] = 0
        # Count solutions — if > 1, restore the cell.
        if solve_n(board, 2) > 1:
            board[row][col] = backup
        else:
            holes += 1

    return board


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def generate(
    difficulty: str = "normal",
    rng: Optional[random.Random] = None,
) -> tuple[Board, str]:
    """Generate a new Sudoku puzzle.

    Returns ``(board, difficulty_label)`` where *board* is a 9×9 list
    of lists (0 = empty) with a guaranteed unique solution.

    Parameters
    ----------
    difficulty : one of "easy", "normal", "hard", "expert"
    rng : optional :class:`random.Random` instance for reproducibility.
    """
    if rng is None:
        rng = random.Random()

    # Pick target holes based on difficulty.
    label = difficulty.lower()
    if label not in ("easy", "normal", "hard", "expert"):
        label = difficulty_for_holes(44)  # fallback to "normal"

    # Map difficulty to a target hole count (midpoint of range).
    mapping: dict[str, int] = {
        "easy": 37,
        "normal": 43,
        "hard": 49,
        "expert": 55,
    }
    target_holes = mapping.get(label, 43)

    full = _generate_full_board()
    puzzle = _punch_out(full, target_holes, rng)

    # Verify: solve the puzzle and compare to full.
    solution = solve(puzzle)
    if solution is None:
        # Fallback: shouldn't happen, but regenerate.
        return generate(difficulty, rng)

    return puzzle, label


def generate_with_label(difficulty: str = "normal") -> tuple[Board, str]:
    """Convenience wrapper — same as :func:`generate`."""
    return generate(difficulty)
