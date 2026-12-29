"""Custom Kivy widgets for the Sudoku board and UI controls.

SudokuBoard draws everything (grid, digits, pencil marks) inside
its Canvas.  No Label children — avoids stale-widget issues.
"""

from __future__ import annotations

from kivy.graphics import Color, Line, Rectangle
from kivy.properties import ListProperty, ObjectProperty
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.widget import Widget


# ---------------------------------------------------------------------------
# SudokuBoard — the 9×9 grid renderer (pure Canvas)
# ---------------------------------------------------------------------------

class SudokuBoard(Widget):
    """A responsive square 9×9 grid drawn entirely in Canvas.

    Kivy properties sync from GameScreen:
        givens / entries / solution  — 9×9 int arrays (0 = empty)
        selected                   — (row, col) or None
        conflicts                  — list of conflicting (row, col)
        pencil_marks               — (row, col) -> set[int]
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
    CONFLICT_COLOR = ListProperty([0.90, 0.25, 0.25, 1.0])
    PENCIL_COLOR = ListProperty([0.3, 0.3, 0.6, 1.0])

    # ── Fonts (resolved at startup) ──
    _font_rg = "fonts/LINESeedJP_TTF_Rg.ttf"
    _font_th = "fonts/LINESeedJP_TTF_Th.ttf"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._cell_size = 0.0
        self._dirty = True  # force first draw

        # Bind all relevant properties → schedule redraw.
        self.bind(
            pos=self._schedule_redraw,
            size=self._schedule_redraw,
            givens=self._schedule_redraw,
            entries=self._schedule_redraw,
            solution=self._schedule_redraw,
            selected=self._schedule_redraw,
            conflicts=self._schedule_redraw,
            pencil_marks=self._schedule_redraw,
            BG_COLOR=self._schedule_redraw,
            GRID_COLOR=self._schedule_redraw,
            THICK_COLOR=self._schedule_redraw,
            GIVEN_COLOR=self._schedule_redraw,
            ENTRY_COLOR=self._schedule_redraw,
            CONFLICT_COLOR=self._schedule_redraw,
            PENCIL_COLOR=self._schedule_redraw,
        )

    # ------------------------------------------------------------------
    # Hit testing
    # ------------------------------------------------------------------

    def hit_test(self, x: float, y: float) -> tuple[int, int] | None:
        """Convert absolute coords → (row, col), or None."""
        if self._cell_size <= 0:
            return None
        rel_x = x - self.pos[0]
        rel_y = self.pos[1] + self.size[1] - y  # flip: 0 at top
        col = int(rel_x / self._cell_size)
        row = int(rel_y / self._cell_size)
        if 0 <= row < 9 and 0 <= col < 9:
            return (row, col)
        return None

    def on_touch_down(self, touch):
        if self.collide_point(*touch.pos):
            cell = self.hit_test(touch.x, touch.y)
            if cell:
                # Find GameScreen (has start_new_game) via parent chain.
                parent = self.parent
                while parent:
                    if hasattr(parent, "start_new_game"):
                        parent.selected = cell
                        return True
                    parent = parent.parent
        return super().on_touch_down(touch)

    # ------------------------------------------------------------------
    # Redraw scheduling (Canvas-only — no Label children)
    # ------------------------------------------------------------------

    def _schedule_redraw(self, *args):
        """Called by property/bind callbacks. Only draws when data changed."""
        if self._dirty:
            self._do_redraw()
            self._dirty = False

    def _do_redraw(self):
        """Rebuild canvas: background, grid, digits, pencil marks."""
        self.canvas.clear()

        with self.canvas:
            # Background
            Color(*self.BG_COLOR)
            Rectangle(pos=(0, 0), size=self.size)

            if self.givens and self.entries:
                self._cell_size = min(self.width, self.size[1]) / 9.0
                self._draw_grid()
                self._draw_highlights()
                self._draw_digits()
                self._draw_pencil_marks()
                self._draw_conflicts()
            else:
                self._cell_size = 0.0

    # ------------------------------------------------------------------
    # Canvas drawing helpers
    # ------------------------------------------------------------------

    def _cell_rect(self, row: int, col: int):
        """Cell rect in widget-local coords (top-left origin)."""
        cs = self._cell_size
        # Kivy canvas: y=0 is bottom. Flip: top row = highest y.
        x = col * cs
        y = (9 - row - 1) * cs  # flip: row 0 at top
        return (x, y, cs, cs)

    def _draw_grid(self):
        """Thin lines between cells, thick lines every 3 cells."""
        cs = self._cell_size
        with self.canvas:
            Color(*self.GRID_COLOR)
            for i in range(1, 9):
                # Vertical thin
                x = i * cs
                Line(points=[x, 0, x, 9 * cs], width=0.5)
                # Horizontal thin
                y = i * cs
                Line(points=[0, y, 9 * cs, y], width=0.5)
            # Thick box borders
            Color(*self.THICK_COLOR)
            for i in (0, 3, 6):
                x = i * cs
                Line(points=[x, 0, x, 9 * cs], width=1.5)
                y = i * cs
                Line(points=[0, y, 9 * cs, y], width=1.5)

    def _draw_highlights(self):
        """Cell background fills (alternating box shading, selection, conflict)."""
        cs = self._cell_size
        with self.canvas:
            for r in range(9):
                for c in range(9):
                    fill = self._cell_fill(r, c)
                    x, y, w, h = self._cell_rect(r, c)
                    Color(fill[0], fill[1], fill[2], 1.0)
                    Rectangle(pos=(x, y), size=(w, h))

    def _cell_fill(self, row: int, col: int) -> tuple[float, float, float]:
        """Background fill color for a cell."""
        # Alternating 3×3 box
        box_r, box_c = row // 3, col // 3
        color = (0.04, 0.04, 0.04) if (box_r + box_c) % 2 == 0 else (0, 0, 0)

        # Selected cell highlight
        if self.selected == (row, col):
            color = (0.30, 0.45, 0.65)

        # Conflict
        if (row, col) in self.conflicts:
            color = (0.60, 0.10, 0.10)

        return color

    def _get_display_digit(self, row: int, col: int) -> int:
        """Digit to display in a cell (entry overrides 0)."""
        if len(self.entries) > row and len(self.entries[0]) > col:
            val = self.entries[row][col]
            if val != 0:
                return val
        if len(self.givens) > row and len(self.givens[0]) > col:
            return self.givens[row][col]
        return 0

    def _draw_digits(self):
        """Draw digits for all filled cells (Canvas text)."""
        cs = self._cell_size
        font_size = max(14, int(cs * 0.55))
        margin_x = cs * 0.15
        margin_y = cs * 0.1

        for r in range(9):
            for c in range(9):
                digit = self._get_display_digit(r, c)
                if digit == 0:
                    continue

                x, y, w, h = self._cell_rect(r, c)
                # Kivy canvas: text origin is bottom-left, baseline.
                tx = x + margin_x
                ty = y + h - margin_y  # from top → flip

                if len(self.givens) > r and len(self.givens[0]) > c:
                    if self.givens[r][c] != 0:
                        color = self.GIVEN_COLOR
                    else:
                        color = self.ENTRY_COLOR
                else:
                    if (r, c) in self.conflicts:
                        color = self.CONFLICT_COLOR
                    else:
                        color = self.ENTRY_COLOR

                with self.canvas:
                    Color(*color)
                    Line(
                        text=str(digit),
                        font_name=self._font_rg,
                        font_size=font_size,
                        position=(tx, ty),
                    )

    def _draw_pencil_marks(self):
        """Draw pencil marks (candidates) inside cells (Canvas text)."""
        cs = self._cell_size
        font_size = max(8, int(cs * 0.2))
        if not self.pencil_marks:
            return

        with self.canvas:
            Color(*self.PENCIL_COLOR)
            for (r, c), marks in self.pencil_marks.items():
                if not marks:
                    continue
                x, y, w, h = self._cell_rect(r, c)
                margin_x = cs * 0.15
                margin_y = cs * 0.1
                sub_w = (w - 2 * margin_x) / 3
                sub_h = (h - 2 * margin_y) / 3

                for idx, d in enumerate(sorted(marks)):
                    sub_r = idx // 3
                    sub_c = idx % 3
                    tx = x + margin_x + sub_c * sub_w
                    ty = y + h - margin_y - (sub_r + 1) * sub_h
                    Line(
                        text=str(d),
                        font_name=self._font_th,
                        font_size=font_size,
                        position=(tx, ty),
                    )

    def _draw_conflicts(self):
        """Red underline for cells with conflicts."""
        cs = self._cell_size
        if not self.conflicts:
            return
        with self.canvas:
            Color(*self.CONFLICT_COLOR)
            for r, c in self.conflicts:
                x, y, w, h = self._cell_rect(r, c)
                Line(
                    points=[x + w * 0.15, y + h * 0.85,
                            x + w * 0.85, y + h * 0.85],
                    width=2,
                )


# ---------------------------------------------------------------------------
# UI control widgets
# ---------------------------------------------------------------------------

class DifficultyBar(BoxLayout):
    """Horizontal bar of difficulty buttons."""

    on_select = ObjectProperty(None, allownone=True)

    def __init__(self, **kwargs):
        super().__init__(spacing=4, size_hint_y=None, height=28, **kwargs)
        for label in ("Easy", "Normal", "Hard", "Expert"):
            btn = Button(
                text=label,
                font_name="fonts/LINESeedJP_TTF_Rg.ttf",
                font_size=sp(11),
                size_hint_x=0.25,
            )
            btn.bind(on_release=lambda *a, l=label.lower(): self._on_select(l))
            self.add_widget(btn)

    def _on_select(self, level: str):
        if self.on_select:
            self.on_select(level)


def sp(size):
    """Simple sp() helper for KV-less usage."""
    from kivy.core.window import Window
    return int(size * Window.width / 960.0)
