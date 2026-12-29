"""Custom Kivy widgets for the Sudoku board and UI controls.

This environment (Mesa/Turnip) does not render Canvas Line well.
Use ONLY Rectangles for the grid + Label children for text.
"""

from __future__ import annotations

from kivy.graphics import Color, Rectangle
from kivy.properties import ListProperty, ObjectProperty
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.widget import Widget


# ---------------------------------------------------------------------------
# SudokuBoard — the 9×9 grid renderer (Rectangles + Labels)
# ---------------------------------------------------------------------------

class SudokuBoard(Widget):
    """9×9 grid using Rectangles (fills + borders) + Label children (text).

    Works on Mesa/Turnip where Canvas Line is unreliable.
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
    BORDER_COLOR = ListProperty([0.35, 0.35, 0.35, 1.0])
    THICK_BORDER_COLOR = ListProperty([0.15, 0.15, 0.15, 1.0])
    # Border thickness (points) — thick enough for Mesa/Turnip Canvas
    _THIN_W = 1.0
    _THICK_W = 3.0
    GIVEN_COLOR = ListProperty([0.12, 0.12, 0.12, 1.0])
    ENTRY_COLOR = ListProperty([0.15, 0.45, 0.85, 1.0])
    CONFLICT_COLOR = ListProperty([0.90, 0.25, 0.25, 1.0])
    PENCIL_COLOR = ListProperty([0.3, 0.3, 0.6, 1.0])

    # Internal
    _cell_size = 0.0
    _cell_labels: list[Label] = []
    _pencil_labels: list[Label] = []

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._dirty = True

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
        if self._cell_size <= 0:
            return None
        rel_x = x - self.pos[0]
        rel_y = self.pos[1] + self.size[1] - y
        col = int(rel_x / self._cell_size)
        row = int(rel_y / self._cell_size)
        if 0 <= row < 9 and 0 <= col < 9:
            return (row, col)
        return None

    def on_touch_down(self, touch):
        if self.collide_point(*touch.pos):
            cell = self.hit_test(touch.x, touch.y)
            if cell:
                parent = self.parent
                while parent:
                    if hasattr(parent, "start_new_game"):
                        parent.selected = cell
                        return True
                    parent = parent.parent
        return super().on_touch_down(touch)

    # ------------------------------------------------------------------
    # Redraw (Rectangles + Labels)
    # ------------------------------------------------------------------

    def _schedule_redraw(self, *args):
        if self._dirty:
            self._do_redraw()
            self._dirty = False

    def _do_redraw(self):
        self.canvas.clear()

        # Board background
        with self.canvas:
            Color(*self.BG_COLOR)
            Rectangle(pos=(0, 0), size=self.size)

        # Draw grid cells (fills + borders) + update Labels.
        if self.givens and self.entries:
            self._cell_size = min(self.width, self.size[1]) / 9.0
            self._draw_cell_rectangles()
            self._update_labels()

    def _draw_cell_rectangles(self):
        """Draw 9×9 cells as Rectangles with borders (all in Canvas)."""
        cs = self._cell_size
        board = 9 * cs
        thin = self._THIN_W  # thin border thickness
        thick = self._THICK_W  # thick border thickness

        with self.canvas:
            # ── Thin borders (gray) ──
            Color(*self.BORDER_COLOR)

            # Vertical thin lines (9 internal boundaries)
            for c in range(1, 9):
                x = c * cs
                Rectangle(pos=(x - thin / 2, 0), size=(thin, board))
            # Horizontal thin lines (9 internal boundaries)
            for r in range(1, 9):
                y = r * cs
                Rectangle(pos=(0, y - thin / 2), size=(board, thin))

            # ── Thick borders (dark) at 3-cell boundaries ──
            Color(*self.THICK_BORDER_COLOR)
            for i in (0, 3, 6):
                x = i * cs
                Rectangle(pos=(x - thick / 2, 0), size=(thick, board))
                y = i * cs
                Rectangle(pos=(0, y - thick / 2), size=(board, thick))

            # ── Cell fills (colored rectangles, on top of borders) ──
            for r in range(9):
                for c in range(9):
                    fill = self._cell_fill(r, c)
                    if fill == (0, 0, 0):
                        continue
                    # inset by half thick border so fills stay inside borders
                    inset = thick / 2
                    x = c * cs + inset
                    y = (9 - r - 1) * cs + inset
                    Color(*fill)
                    Rectangle(
                        pos=(x, y),
                        size=(cs - thick, cs - thick),
                    )

    def _cell_fill(self, row: int, col: int) -> tuple[float, float, float]:
        box_r, box_c = row // 3, col // 3
        color = (0.04, 0.04, 0.04) if (box_r + box_c) % 2 == 0 else (0, 0, 0)

        if self.selected == (row, col):
            color = (0.30, 0.45, 0.65)

        if (row, col) in self.conflicts:
            color = (0.60, 0.10, 0.10)

        return color

    def _get_display_digit(self, row: int, col: int) -> int:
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
        cs = self._cell_size
        if cs <= 0:
            return

        margin_x = cs * 0.15
        margin_y = cs * 0.1
        font_size = max(14, int(cs * 0.55))

        # Remove old labels
        for lbl in self._cell_labels + self._pencil_labels:
            if lbl.parent:
                lbl.parent.remove_widget(lbl)
        self._cell_labels.clear()
        self._pencil_labels.clear()

        # Digit labels
        for r in range(9):
            for c in range(9):
                digit = self._get_display_digit(r, c)
                if digit == 0:
                    continue

                x = c * cs + margin_x
                y = (9 - r - 1) * cs + cs - margin_y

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
                    font_name=self._font_rg,
                    font_size=font_size,
                    color=color,
                    pos=(x, y),
                )
                self.add_widget(lbl)
                self._cell_labels.append(lbl)

        # Pencil mark labels
        if not self.pencil_marks:
            return

        font_th = self._font_th
        font_size_th = max(8, int(cs * 0.2))

        for (r, c), marks in self.pencil_marks.items():
            if not marks:
                continue
            sub_w = (cs - 2 * margin_x) / 3
            sub_h = (cs - 2 * margin_y) / 3

            for idx, d in enumerate(sorted(marks)):
                sub_r = idx // 3
                sub_c = idx % 3
                x = c * cs + margin_x + sub_c * sub_w
                y = (9 - r - 1) * cs + cs - margin_y - (sub_r + 1) * sub_h

                lbl = Label(
                    text=str(d),
                    font_name=font_th,
                    font_size=font_size_th,
                    color=self.PENCIL_COLOR,
                    pos=(x, y),
                )
                self.add_widget(lbl)
                self._pencil_labels.append(lbl)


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
