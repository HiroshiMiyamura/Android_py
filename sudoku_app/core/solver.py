"""Sudoku solver using backtracking with constraint propagation.

Provides:
- `solve(board) -> list[int, ...]` — flatten solution row by row.
- `solve_n(board, n) -> int` — count up to *n* solutions (for uniqueness).
- `logical_singles(board) -> dict[int, int]: (row, col) -> digit` —
  human-like single-candidate spots (for hint system).
"""

from __future__ import annotations

from typing import List, Optional

# ---------------------------------------------------------------------------
# Types
# ---------------------------------------------------------------------------

# Board is a 9×9 list of ints (0 = empty).
Board = List[List[int]]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _cells(board: Board) -> List[tuple[int, int]]:
    """Yield (row, col) of every empty cell."""
    return [(r, c) for r in range(9) for c in range(9) if board[r][c] == 0]


def _valid(board: Board, row: int, col: int, digit: int) -> bool:
    """Check if *digit* can be placed at (row, col)."""
    for i in range(9):
        if board[row][i] == digit:
            return False
        if board[i][col] == digit:
            return False
    box_r, box_c = 3 * (row // 3), 3 * (col // 3)
    for r in range(box_r, box_r + 3):
        for c in range(box_c, box_c + 3):
            if board[r][c] == digit:
                return False
    return True


def _flatten(board: Board) -> list[int]:
    """Flatten the 9×9 board to 81 ints, row by row."""
    return [board[r][c] for r in range(9) for c in range(9)]


def _unflatten(flat: list[int]) -> Board:
    """Reconstruct a 9×9 board from 81 ints."""
    return [flat[r * 9:(r + 1) * 9] for r in range(9)]


# ---------------------------------------------------------------------------
# Backtracking solver
# ---------------------------------------------------------------------------

def solve(board: Board) -> Optional[list[int]]:
    """Solve a Sudoku board.  Returns the 81-int solution or *None*."""
    b = [row[:] for row in board]  # copy

    def _search() -> bool:
        empty = _cells(b)
        if not empty:
            return True
        # MRV: pick the cell with fewest candidates.
        row, col = min(empty, key=lambda rc: sum(1 for d in range(1, 10) if _valid(b, rc[0], rc[1], d)))
        for d in range(1, 10):
            if _valid(b, row, col, d):
                b[row][col] = d
                if _search():
                    return True
                b[row][col] = 0
        return False

    if _search():
        return _flatten(b)
    return None


def solve_n(board: Board, n: int = 2) -> int:
    """Count solutions up to *n* (returns at most *n*)."""
    b = [row[:] for row in board]
    count = 0

    def _search() -> bool:
        nonlocal count
        empty = _cells(b)
        if not empty:
            count += 1
            return count >= n
        row, col = min(empty, key=lambda rc: sum(1 for d in range(1, 10) if _valid(b, rc[0], rc[1], d)))
        for d in range(1, 10):
            if _valid(b, row, col, d):
                b[row][col] = d
                if _search():
                    return True
                b[row][col] = 0
        return False

    _search()
    return count


# ---------------------------------------------------------------------------
# Logical hint solver (human-style "naked singles")
# ---------------------------------------------------------------------------

def logical_singles(board: Board) -> dict[tuple[int, int], int]:
    """Find cells that have exactly one candidate (naked singles).

    Returns ``(row, col) -> digit`` for every cell solvable by this method.
    """
    result: dict[tuple[int, int], int] = {}
    b = [row[:] for row in board]
    changed = True
    while changed:
        changed = False
        for r in range(9):
            for c in range(9):
                if b[r][c] != 0:
                    continue
                candidates = [d for d in range(1, 10) if _valid(b, r, c, d)]
                if len(candidates) == 1:
                    b[r][c] = candidates[0]
                    result[(r, c)] = candidates[0]
                    changed = True
    return result
