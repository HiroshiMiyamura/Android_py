"""Canonical game state with undo/redo, timer, and conflict detection."""

from __future__ import annotations

import time
from typing import List, Optional

# Board is 9×9; 0 = empty.
Board = List[List[int]]


class GameState:
    """Holds all state for a single Sudoku game."""

    def __init__(self, givens: Board, solution: Board, difficulty: str):
        """
        Parameters
        ----------
        givens : 9×9 board with givens (0 = to-be-filled by player).
        solution : 9×9 complete solution.
        difficulty : label from generator (e.g. "easy").
        """
        self.givens: Board = [row[:] for row in givens]
        self.solution: Board = [row[:] for row in solution]
        self.difficulty: str = difficulty
        # Current user entries (mirror of givens shape, 0 = empty).
        self.entries: Board = [[0] * 9 for _ in range(9)]
        # Tentative (仮決め) digits — mirror of givens shape, 0 = empty.
        # Rendered light grey; excluded from conflict detection and the
        # win check; converted to confirmed entries by confirm_tentatives().
        self.tentative: Board = [[0] * 9 for _ in range(9)]
        # Pencil marks per cell: dict[(r, c)] -> set[int].
        self.pencil_marks: dict[tuple[int, int], set[int]] = {}
        # Timer.
        self.start_time: float = time.time()
        self.elapsed: float = 0.0
        self.paused: bool = False
        # Undo / redo stacks — each entry is (row, col, old_value, new_value).
        self._undo: list[tuple[int, int, int, int]] = []
        self._redo: list[tuple[int, int, int, int]] = []
        self._game_over: bool = False

    # ------------------------------------------------------------------
    # Accessors
    # ------------------------------------------------------------------

    @property
    def game_over(self) -> bool:
        return self._game_over

    @property
    def elapsed_time(self) -> float:
        if not self.paused:
            return self.elapsed + (time.time() - self.start_time)
        return self.elapsed

    def is_given(self, row: int, col: int) -> bool:
        """Check if cell (row, col) is a given (clue)."""
        return self.givens[row][col] != 0

    def current(self, row: int, col: int) -> int:
        return self.entries[row][col]

    @property
    def givens_board(self) -> Board:
        return self.givens

    @property
    def solution_board(self) -> Board:
        return self.solution

    # ------------------------------------------------------------------
    # Digit entry
    # ------------------------------------------------------------------

    def enter_digit(self, row: int, col: int, digit: int) -> bool:
        """Enter *digit* at (row, col).  Returns False if invalid."""
        if self._game_over:
            return False
        if self.is_given(row, col):
            return False
        if digit < 1 or digit > 9:
            return False

        old = self.entries[row][col]
        # Check for immediate conflict (against givens and other entries).
        if self._has_conflict(row, col, digit):
            return False

        self.entries[row][col] = digit
        self._undo.append((row, col, old, digit))
        self._redo.clear()

        # Remove this cell's pencil marks / tentative digit if digit was entered.
        key = (row, col)
        self.pencil_marks.pop(key, None)
        self.tentative[row][col] = 0

        # Check win.
        if self._is_solved():
            self._game_over = True

        return True

    def erase(self, row: int, col: int) -> bool:
        """Erase the user entry (or tentative digit) at (row, col)."""
        if self._game_over:
            return False
        if self.is_given(row, col):
            return False
        old = self.entries[row][col]
        had_tentative = self.tentative[row][col] != 0
        if old == 0 and not had_tentative:
            return False
        if old != 0:
            self._undo.append((row, col, old, 0))
            self._redo.clear()
            self.entries[row][col] = 0
        self.tentative[row][col] = 0
        return True

    # ------------------------------------------------------------------
    # Tentative digits (数値仮決め)
    # ------------------------------------------------------------------

    def enter_tentative(self, row: int, col: int, digit: int) -> bool:
        """Place a *tentative* digit at (row, col).  Returns False if invalid.

        Tentative digits are grey "what-if" values: they do not participate
        in conflict detection and do not count toward the win check.  A cell
        may hold at most one tentative digit; entering a new one replaces it.
        """
        if self._game_over:
            return False
        if self.is_given(row, col):
            return False
        if digit < 1 or digit > 9:
            return False
        # A confirmed entry wins over a tentative one — don't shadow it.
        if self.entries[row][col] != 0:
            return False
        self.tentative[row][col] = digit
        # A tentative digit replaces any pencil marks in this cell.
        self.pencil_marks.pop((row, col), None)
        return True

    def confirm_tentatives(self) -> int:
        """Promote every tentative digit to a confirmed entry.

        Returns the number of cells changed.  Each promotion is pushed onto
        the undo stack as a normal entry move, so 戻す reverses them one by
        one.  Conflicts are *not* blocked here — the board's conflict
        highlighting surfaces any duplicates after the bulk promotion.
        """
        count = 0
        for r in range(9):
            for c in range(9):
                d = self.tentative[r][c]
                if d == 0 or self.entries[r][c] != 0 or self.is_given(r, c):
                    continue
                self.entries[r][c] = d
                self.tentative[r][c] = 0
                self._undo.append((r, c, 0, d))
                self._redo.clear()
                count += 1
        if count and self._is_solved():
            self._game_over = True
        return count

    def clear_tentatives(self) -> int:
        """Remove every tentative digit.  Returns the number removed."""
        count = 0
        for r in range(9):
            for c in range(9):
                if self.tentative[r][c] != 0:
                    self.tentative[r][c] = 0
                    count += 1
        return count

    @property
    def has_tentatives(self) -> bool:
        """True if any tentative digit is on the board."""
        return any(self.tentative[r][c] for r in range(9) for c in range(9))

    def set_pencil(self, row: int, col: int, digit: int, toggle: bool = True) -> bool:
        """Toggle *digit* in pencil marks for (row, col)."""
        if self._game_over:
            return False
        if self.is_given(row, col):
            return False
        if digit < 1 or digit > 9:
            return False
        key = (row, col)
        if key not in self.pencil_marks:
            self.pencil_marks[key] = set()
        if toggle:
            if digit in self.pencil_marks[key]:
                self.pencil_marks[key].discard(digit)
                if not self.pencil_marks[key]:
                    del self.pencil_marks[key]
            else:
                self.pencil_marks[key].add(digit)
        else:
            self.pencil_marks[key].add(digit)
        return True

    def clear_pencils(self, row: int, col: int):
        """Remove all pencil marks for a cell."""
        self.pencil_marks.pop((row, col), None)

    # ------------------------------------------------------------------
    # Undo / Redo
    # ------------------------------------------------------------------

    @property
    def can_undo(self) -> bool:
        return len(self._undo) > 0

    @property
    def can_redo(self) -> bool:
        return len(self._redo) > 0

    def undo(self) -> bool:
        if not self._undo:
            return False
        row, col, old, new = self._undo.pop()
        self.entries[row][col] = old
        self._redo.append((row, col, old, new))
        # Reset game-over in case it was won before the last move.
        self._game_over = False
        return True

    def redo(self) -> bool:
        if not self._redo:
            return False
        row, col, old, new = self._redo.pop()
        self.entries[row][col] = new
        self._undo.append((row, col, old, new))
        if self._is_solved():
            self._game_over = True
        return True

    def clear_history(self):
        """Clear undo/redo (e.g. on new game)."""
        self._undo.clear()
        self._redo.clear()

    # ------------------------------------------------------------------
    # Timer
    # ------------------------------------------------------------------

    def pause(self):
        if not self.paused:
            self.elapsed += time.time() - self.start_time
            self.paused = True

    def resume(self):
        if self.paused:
            self.start_time = time.time()
            self.paused = False

    def reset_timer(self):
        self.elapsed = 0.0
        self.start_time = time.time()
        self.paused = False

    # ------------------------------------------------------------------
    # Conflict / win detection
    # ------------------------------------------------------------------

    def _cell(self, row: int, col: int) -> int:
        """Display value of a cell (entry overrides given)."""
        return self.entries[row][col] or self.givens[row][col]

    def _has_conflict(self, row: int, col: int, digit: int) -> bool:
        """Check if *digit* at (row, col) conflicts with row/column/box.

        Conflicts are checked against both givens and other entries.
        """
        for c in range(9):
            if c != col and self._cell(row, c) == digit:
                return True
        for r in range(9):
            if r != row and self._cell(r, col) == digit:
                return True
        box_r, box_c = 3 * (row // 3), 3 * (col // 3)
        for r in range(box_r, box_r + 3):
            for c in range(box_c, box_c + 3):
                if (r, c) != (row, col) and self._cell(r, c) == digit:
                    return True
        return False

    @property
    def conflicts(self) -> List[tuple[int, int]]:
        """Return list of (row, col) that have conflicts."""
        conflict_cells: List[tuple[int, int]] = []
        for r in range(9):
            for c in range(9):
                d = self.entries[r][c]
                if d == 0:
                    continue
                if self._has_conflict(r, c, d):
                    conflict_cells.append((r, c))
                # NOTE: no `break` here — each (r, c) is visited exactly once,
                # so there is no double-counting.  Breaking out of the column
                # loop would skip later conflicting cells in the same row (e.g.
                # two identical digits side by side), leaving them unhighlighted.
        return conflict_cells

    def _is_solved(self) -> bool:
        """Check if all cells are filled correctly (combining givens + entries)."""
        for r in range(9):
            for c in range(9):
                display = self.givens[r][c] if self.givens[r][c] != 0 else self.entries[r][c]
                if display != self.solution[r][c]:
                    return False
        return True

    def get_conflict_at(self, row: int, col: int) -> bool:
        """Check if a specific cell has a conflict."""
        d = self.entries[row][col]
        if d == 0:
            return False
        return self._has_conflict(row, col, d)

    # ------------------------------------------------------------------
    # Serialization helpers (for save/restore)
    # ------------------------------------------------------------------

    def to_dict(self) -> dict:
        """Serialize state to a dictionary."""
        return {
            "givens": self.givens,
            "solution": self.solution,
            "difficulty": self.difficulty,
            "entries": self.entries,
            "tentative": self.tentative,
            "pencil_marks": {f"{r},{c}": sorted(v) for (r, c), v in self.pencil_marks.items()},
            "elapsed": self.elapsed_time,
            "game_over": self._game_over,
            "difficulty_label": self.difficulty,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "GameState":
        """Restore state from a dictionary."""
        givens = data["givens"]
        solution = data["solution"]
        difficulty = data.get("difficulty", "normal")
        state = cls(givens, solution, difficulty)
        state.entries = data.get("entries", [[0] * 9 for _ in range(9)])
        state.tentative = data.get("tentative", [[0] * 9 for _ in range(9)])
        state.elapsed = data.get("elapsed", 0.0)
        state._game_over = data.get("game_over", False)
        pm = data.get("pencil_marks", {})
        for key, digits in pm.items():
            if isinstance(key, str) and "," in key:
                r, c = map(int, key.split(",", 1))
                state.pencil_marks[(r, c)] = set(digits)
        return state
