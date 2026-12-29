"""Custom Kivy widgets for the Sudoku board and UI controls.

SudokuBoard draws background + grid in Canvas, and uses Label children
for digits and pencil marks.  This approach works reliably on Kivy 2.3.
"""

from __future__ import annotations

from kivy.graphics import Color, Line, Rectangle
from kivy.properties import ListProperty, ObjectProperty
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.widget import Widget


# ---------------------------------------------------------------------------
# SudokuBoard — the 9×9 grid renderer
# ---------------------------------------------------------------------------

class SudokuBoard(Widget):
    """A responsive square 9×9 grid.

    Canvas: background, grid lines.
    Label children: digits, pencil marks (updated on data change).
    """

    # ── Data ──
    givens = ListProperty([])
    entries = ListProperty([])
    solution = ListProperty([])
    selected = ObjectProperty(None, allownone=True)
    conflicts = ListProperty([])
    pencil_marks = ObjectProperty(None, allownone=True)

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

    # Internal caches
    _cell_size = 0.0
    _digit_labels: list[Label] = []
    _pencil_labels: list[Label] = []

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._dirty = True  # force first draw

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
                # Find GameScreen via parent chain and set selected.
                parent = self.parent
                while parent:
                    if hasattr(parent, "start_new_game"):
                        parent.selected = cell
                        return True
                    parent = parent.parent
        return super().on_touch_down(touch)

    # ------------------------------------------------------------------
    # Redraw (Canvas + persistent Labels)
    # ------------------------------------------------------------------

    def _schedule_redraw(self, *args):
        if self._dirty:
            self._do_redraw()
            self._dirty = False

    def _do_redraw(self):
        """Update Canvas (background + grid) and Label children (digits)."""
        self.canvas.clear()

        with self.canvas:
            Color(*self.BG_COLOR)
            Rectangle(pos=(0, 0), size=self.size)

            if self.givens and self.entries:
                self._cell_size = min(self.width, self.size[1]) / 9.0
                self._draw_grid()

        # Update Label children (digits, pencil marks).
        self._update_labels()

    # ------------------------------------------------------------------
    # Canvas helpers (widget-local coords: 0,0 = bottom-left)
    # ------------------------------------------------------------------

    def _cell_rect(self, row: int, col: int):
        """Cell rect in canvas coords (0,0 = bottom-left)."""
        cs = self._cell_size
        x = col * cs
        y = (9 - row - 1) * cs
        return (x, y, cs, cs)

    def _draw_grid(self):
        cs = self._cell_size
        with self.canvas:
            Color(*self.GRID_COLOR)
            for i in range(1, 9):
                x = i * cs
                Line(points=[x, 0, x, 9 * cs], width=0.5)
                y = i * cs
                Line(points=[0, y, 9 * cs, y], width=0.5)
            Color(*self.THICK_COLOR)
            for i in (0, 3, 6):
                x = i * cs
                Line(points=[x, 0, x, 9 * cs], width=1.5)
                y = i * cs
                Line(points=[0, y, 9 * cs, y], width=1.5)

    def _draw_highlights(self):
        """Cell background fills (Canvas) — optional overlay."""
        cs = self._cell_size
        with self.canvas:
            for r in range(9):
                for c in range(9):
                    fill = self._cell_fill(r, c)
                    x, y, w, h = self._cell_rect(r, c)
                    Color(fill[0], fill[1], fill[2], 0.3)  # semi-transparent
                    Rectangle(pos=(x, y), size=(w, h))

    def _cell_fill(self, row: int, col: int) -> tuple[float, float, float]:
        """Background fill color (rgba) for a cell."""
        box_r, box_c = row // 3, col // 3
        color = (0.04, 0.04, 0.04) if (box_r + box_c) % 2 == 0 else (0, 0, 0)

        if self.selected == (row, col):
            color = (0.30, 0.45, 0.65)

        if (row, col) in self.conflicts:
            color = (0.60, 0.10, 0.10)

        return color

    def _get_display_digit(self, row: int, col: int) -> int:
        """Digit to display in a cell."""
        if len(self.entries) > row and len(self.entries[0]) > col:
            val = self.entries[row][col]
            if val != 0:
                return val
        if len(self.givens) > row and len(self.givens[0]) > col:
            return self.givens[row][col]
        return 0

    # ------------------------------------------------------------------
    # Label children (persistent, updated on redraw)
    # ------------------------------------------------------------------

    def _update_labels(self):
        """Create or update Label children for digits and pencil marks."""
        cs = self._cell_size
        font_size = max(14, int(cs * 0.55))
        font_name = self._font_rg
        margin_x = cs * 0.15
        margin_y = cs * 0.1

        # Remove old digit labels
        for lbl in self._digit_labels:
            if lbl.parent:
                lbl.parent.remove_widget(lbl)
        self._digit_labels.clear()

        # Create/update digit labels
        for r in range(9):
            for c in range(9):
                digit = self._get_display_digit(r, c)
                if digit == 0:
                    continue

                x, y, w, h = self._cell_rect(r, c)
                # Position: center of cell, Kivy canvas (0,0 = bottom-left)
                cx = x + w / 2
                cy = y + h / 2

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

                lbl = Label(
                    text=str(digit),
                    font_name=font_name,
                    font_size=font_size,
                    color=color,
                    pos=(cx - w / 2 + margin_x, cy - h / 2 + margin_y),
                )
                self.add_widget(lbl)
                self._digit_labels.append(lbl)

        # Pencil mark labels
        for lbl in self._pencil_labels:
            if lbl.parent:
                lbl.parent.remove_widget(lbl)
        self._pencil_labels.clear()

        if not self.pencil_marks:
            return  # no pencil marks

        font_th = self._font_th
        font_size_th = max(8, int(cs * 0.2))

        for (r, c), marks in self.pencil_marks.items():
            if not marks:
                continue
            x, y, w, h = self._cell_rect(r, c)
            sub_w = (w - 2 * margin_x) / 3
            sub_h = (h - 2 * margin_y) / 3

            for idx, d in enumerate(sorted(marks)):
                sub_r = idx // 3
                sub_c = idx % 3
                cx = x + margin_x + sub_c * sub_w
                cy = y + h - margin_y - (sub_r + 1) * sub_h

                lbl = Label(
                    text=str(d),
                    font_name=font_th,
                    font_size=font_size_th,
                    color=self.PENCIL_COLOR,
                    pos=(cx, cy),
                )
                self.add_widget(lbl)
                self._pencil_labels.append(lbl)

        # Conflicts — draw as Canvas underline (simple line).
        self._draw_conflicts_canvas()

    def _draw_conflicts_canvas(self):
        """Draw conflict underlines (thin Canvas lines)."""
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
