"""Custom Kivy widgets for the Sudoku board and UI controls.

SudokuBoard draws its grid, digits, highlights, and pencil marks
entirely via Python Canvas instructions.
"""

from __future__ import annotations

from kivy.core.text import Label as KivyLabel
from kivy.graphics import Color, Line, Rectangle
from kivy.properties import ListProperty, ObjectProperty
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.widget import Widget
from kivy.uix.stencilview import StencilView
from kivy.utils import get_color_from_hex


def sp(size):
    """Simple sp() helper for KV-less usage."""
    from kivy.core.window import Window
    return int(size * Window.pixel_density / 96.0)


# ---------------------------------------------------------------------------
# SudokuBoard — the 9×9 grid renderer
# ---------------------------------------------------------------------------

class SudokuBoard(Widget):
    """A responsive square 9×9 grid with full Canvas rendering.

    Properties (synced from GameScreen):
        givens / entries / solution  — 9×9 int arrays (0 = empty)
        selected                   — (row, col) or None
        conflicts                  — list of conflicting (row, col)
        pencil_marks               — (row, col) -> set[int]

    Colors (configurable via KV or Python):
        BG_COLOR, GRID_COLOR, THICK_COLOR
        GIVEN_COLOR, ENTRY_COLOR, SELECTED_COLOR, CONFLICT_COLOR
        MATCH_COLOR, PENCIL_COLOR
    """

    # ── Data ──
    givens = ListProperty([])
    entries = ListProperty([])
    solution = ListProperty([])
    selected = ObjectProperty(None, allownone=True)
    conflicts = ListProperty([])
    pencil_marks = ObjectProperty(dict, allownone=True)

    # ── Colors ──
    BG_COLOR = ListProperty([0.95, 0.95, 0.93, 1.0])
    GRID_COLOR = ListProperty([0.35, 0.35, 0.35, 1.0])
    THICK_COLOR = ListProperty([0.2, 0.2, 0.2, 1.0])
    GIVEN_COLOR = ListProperty([0.12, 0.12, 0.12, 1.0])
    ENTRY_COLOR = ListProperty([0.15, 0.45, 0.85, 1.0])
    SELECTED_COLOR = ListProperty([0.70, 0.85, 1.0, 0.35])
    CONFLICT_COLOR = ListProperty([0.90, 0.25, 0.25, 0.30])
    MATCH_COLOR = ListProperty([0.90, 0.90, 0.65, 0.30])
    PENCIL_COLOR = ListProperty([0.3, 0.3, 0.6, 1.0])

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._cell_size = 0.0
        self._cell_bg_cache: dict[tuple[int, int], tuple[float, float, float]] = {}
        self.bind(
            pos=self._schedule_redraw,
            size=self._schedule_redraw,
            givens=self._schedule_redraw,
            entries=self._schedule_redraw,
            solution=self._schedule_redraw,
            selected=self._schedule_redraw,
            conflicts=self._schedule_redraw,
            pencil_marks=self._schedule_redraw,
        )

    # ------------------------------------------------------------------
    # Hit testing
    # ------------------------------------------------------------------

    def hit_test(self, x: float, y: float) -> tuple[int, int] | None:
        """Convert absolute coordinates → (row, col), or None."""
        if self._cell_size <= 0:
            return None
        rel_x = x - self.pos[0]
        rel_y = self.pos[1] + self.size[1] - y  # flip Kivy y
        col = int(rel_x / self._cell_size)
        row = int(rel_y / self._cell_size)
        if 0 <= row < 9 and 0 <= col < 9:
            return (row, col)
        return None

    def on_touch_down(self, touch):
        if self.collide_point(*touch.pos):
            cell = self.hit_test(touch.x, touch.y)
            if cell:
                # Bubble up selected cell event.
                if hasattr(self, "parent") and self.parent:
                    root = self
                    while root and not hasattr(root, "start_new_game"):
                        root = root.parent
                    if root and hasattr(root, "selected"):
                        root.selected = cell
                return True
        return super().on_touch_down(touch)

    # ------------------------------------------------------------------
    # Drawing
    # ------------------------------------------------------------------

    def _schedule_redraw(self, *args):
        self._do_redraw()

    def _do_redraw(self):
        """Rebuild the canvas: background, grid, digits, highlights."""
        # Clear and rebuild canvas (simplest correct approach).
        self.canvas.clear()

        with self.canvas:
            # Background
            Color(*self.BG_COLOR)
            Rectangle(pos=self.pos, size=self.size)

            if self.givens and self.entries:
                self._cell_size = min(self.width, self.size[1]) / 9.0
                self._draw_grid()
                self._draw_highlights()
                self._draw_digits()
                self._draw_pencil_marks()
                self._draw_conflicts()
            else:
                self._cell_size = 0.0

    def _cell_rect(self, row: int, col: int):
        """Return (x, y, w, h) for a cell."""
        cs = self._cell_size
        x = col * cs
        y = self.pos[1] + self.size[1] - (row + 1) * cs
        return (x, y, cs, cs)

    def _draw_grid(self):
        """Draw 9×9 grid lines (thick every 3 cells)."""
        cs = self._cell_size
        with self.canvas:
            # Thin lines
            Color(*self.GRID_COLOR)
            for i in range(10):
                x = self.pos[0] + i * cs
                Line(points=[x, self.pos[1], x, self.pos[1] + self.size[1]], width=0.5)
                y = self.pos[1] + i * cs
                Line(points=[self.pos[0], y, self.pos[0] + self.size[1], y], width=0.5)
            # Thick box borders
            Color(*self.THICK_COLOR)
            for i in range(4):
                x = self.pos[0] + i * 3 * cs
                Line(points=[x, self.pos[1], x, self.pos[1] + self.size[1]], width=1.5)
                y = self.pos[1] + i * 3 * cs
                Line(points=[self.pos[0], y, self.pos[0] + self.size[1], y], width=1.5)

    def _cell_bg(self, row: int, col: int) -> tuple[float, float, float]:
        """Return the background fill color for a cell."""
        key = (row, col)
        if key in self._cell_bg_cache:
            return self._cell_bg_cache[key]

        cs = self._cell_size
        color = (0, 0, 0)  # default: no overlay

        # Alternating 3×3 box shading
        box_r, box_c = row // 3, col // 3
        if (box_r + box_c) % 2 == 0:
            color = (0.04, 0.04, 0.04)  # slight darkening

        # Selected cell
        if self.selected == (row, col):
            color = (0.30, 0.45, 0.65)

        # Conflict
        if (row, col) in self.conflicts:
            color = (0.60, 0.10, 0.10)

        # Highlight matching digits (selected cell's digit highlights all same)
        if self.selected:
            sr, sc = self.selected
            sel_digit = self._get_display_digit(sr, sc)
            if sel_digit and self._get_display_digit(row, col) == sel_digit:
                color = (0.15, 0.15, 0.05)

        self._cell_bg_cache[key] = color
        return color

    def _draw_highlights(self):
        """Draw cell background fills."""
        self._cell_bg_cache.clear()
        cs = self._cell_size
        with self.canvas:
            for r in range(9):
                for c in range(9):
                    fill = self._cell_bg(r, c)
                    x, y, w, h = self._cell_rect(r, c)
                    Color(fill[0], fill[1], fill[2], 1.0)
                    Rectangle(pos=(x, y), size=(w, h))

    def _get_display_digit(self, row: int, col: int) -> int:
        """Get the digit to display in a cell (entry or givens)."""
        if (len(self.entries) > row and len(self.entries[0]) > col):
            val = self.entries[row][col]
            if val != 0:
                return val
        if (len(self.givens) > row and len(self.givens[0]) > col):
            return self.givens[row][col]
        return 0

    def _draw_digits(self):
        """Draw digits for all filled cells."""
        # Label caching: reuse Labels instead of creating each frame.
        cs = self._cell_size
        font_size = max(14, int(cs * 0.55))
        font_name = "fonts/LINESeedJP_TTF_Rg.ttf"

        for r in range(9):
            for c in range(9):
                digit = self._get_display_digit(r, c)
                if digit == 0:
                    continue

                x, y, w, h = self._cell_rect(r, c)
                cx = x + w / 2
                cy = y + h / 2

                is_given = (len(self.givens) > r and len(self.givens[0]) > c
                            and self.givens[r][c] != 0)

                if is_given:
                    color = self.GIVEN_COLOR
                else:
                    # Check conflict
                    if (r, c) in self.conflicts:
                        color = self.CONFLICT_COLOR[:3] + (1.0,)
                    else:
                        color = self.ENTRY_COLOR

                lbl = Label(
                    text=str(digit),
                    font_name=font_name,
                    font_size=font_size,
                    color=color,
                    pos=(cx - w / 2 + cs * 0.15, cy - h / 2 + cs * 0.1),
                )
                self.add_widget(lbl)

    def _draw_pencil_marks(self):
        """Draw pencil marks (candidates) within a cell."""
        cs = self._cell_size
        font_size = max(8, int(cs * 0.2))
        if not self.pencil_marks:
            return

        for (r, c), marks in self.pencil_marks.items():
            if not marks:
                continue
            x, y, w, h = self._cell_rect(r, c)
            margin_x = cs * 0.15
            margin_y = cs * 0.1
            # 3×3 grid of pencil marks within the cell
            sub_w = (w - 2 * margin_x) / 3
            sub_h = (h - 2 * margin_y) / 3

            for idx, d in enumerate(sorted(marks)):
                sub_r = idx // 3
                sub_c = idx % 3
                lbl = Label(
                    text=str(d),
                    font_name="fonts/LINESeedJP_TTF_Th.ttf",
                    font_size=font_size,
                    color=self.PENCIL_COLOR,
                    pos=(
                        x + margin_x + sub_c * sub_w,
                        y + h - margin_y - (sub_r + 1) * sub_h,
                    ),
                )
                self.add_widget(lbl)

    def _draw_conflicts(self):
        """Draw red underlines for conflicting cells."""
        cs = self._cell_size
        with self.canvas:
            Color(*self.CONFLICT_COLOR)
            for r, c in self.conflicts:
                x, y, w, h = self._cell_rect(r, c)
                Line(
                    points=[x + w * 0.15, y + h * 0.85, x + w * 0.85, y + h * 0.85],
                    width=2,
                )

    # ------------------------------------------------------------------
    # Widget lifecycle — remove Labels on each redraw
    # ------------------------------------------------------------------

    def _do_redraw(self):
        self.canvas.clear()
        # Remove any Label children from previous frame.
        widgets_to_remove = [w for w in self.children if isinstance(w, Label)]
        for w in widgets_to_remove:
            self.remove_widget(w)

        with self.canvas:
            Color(*self.BG_COLOR)
            Rectangle(pos=self.pos, size=self.size)

            if self.givens and self.entries:
                self._cell_size = min(self.width, self.size[1]) / 9.0
                self._draw_grid()
                self._cell_bg_cache.clear()
                self._draw_highlights()
                self._draw_digits()
                self._draw_pencil_marks()
                self._draw_conflicts()
            else:
                self._cell_size = 0.0


# ---------------------------------------------------------------------------
# UI control widgets
# ---------------------------------------------------------------------------

class DifficultyBar(Widget):
    """Horizontal bar of difficulty buttons."""

    on_select = ObjectProperty(None, allownone=True)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        from kivy.uix.boxlayout import BoxLayout

        self._layout = BoxLayout(spacing=4, size_hint_y=None, height=28)
        for label in ("Easy", "Normal", "Hard", "Expert"):
            btn = Button(
                text=label,
                font_name="fonts/LINESeedJP_TTF_Rg.ttf",
                font_size=sp(11),
                size_hint_x=0.25,
            )
            btn.bind(on_release=lambda *a, l=label.lower(): self._on_select(l))
            self._layout.add_widget(btn)
        self.add_widget(self._layout)

    def _on_select(self, level: str):
        if self.on_select:
            self.on_select(level)
