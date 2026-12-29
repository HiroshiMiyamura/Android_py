"""Custom Kivy widgets for the Sudoku board and UI controls.

This environment (Mesa/Turnip on Android) does NOT render Canvas reliably.
Build the board entirely with Widget children:
  - GridLayout for the 9×9 cell grid (automatic positioning)
  - Label children for text (digits + pencil marks)
  - Button children for cell background coloring
"""

from __future__ import annotations

from kivy.properties import ListProperty, ObjectProperty
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.widget import Widget


# ---------------------------------------------------------------------------
# SudokuBoard — pure Widget children (GridLayout + Labels)
# ---------------------------------------------------------------------------

class SudokuBoard(Widget):
    """9×9 grid built with Widget children only (no Canvas).

    Uses a GridLayout (9×9) for automatic cell positioning.
    Label children for text.  Button (Widget) for colored fills.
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
    GIVEN_COLOR = ListProperty([0.12, 0.12, 0.12, 1.0])
    ENTRY_COLOR = ListProperty([0.15, 0.45, 0.85, 1.0])
    CONFLICT_COLOR = ListProperty([0.90, 0.25, 0.25, 1.0])
    PENCIL_COLOR = ListProperty([0.3, 0.3, 0.6, 1.0])

    # Internal
    _grid: GridLayout | None = None
    _cell_widgets: list[Widget] = []   # cell fills (Widgets)
    _digit_labels: list[Label] = []
    _pencil_labels: list[Label] = []
    _dirty = True

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        # Build a GridLayout (9 cols, 9 rows) as the board content.
        self._grid = GridLayout(cols=9, rows=9)
        self._grid.spacing = 1  # gap between cells (border)
        self.add_widget(self._grid)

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
        if self._grid is None or not self.givens:
            return None
        # Use relative position to find the cell index.
        if not self.collide_point(x, y):
            return None
        # Map abs coords to relative coords within the board.
        rel_x = x - self.pos[0]
        rel_y = self.pos[1] + self.size[1] - y  # flip: 0 at top
        # Approximate cell size (board has spacing).
        board_w = self.width
        board_h = self.height
        cs_w = board_w / 9.0
        cs_h = board_h / 9.0
        col = int(rel_x / cs_w)
        row = int(rel_y / cs_h)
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
    # Redraw (Widgets only — no Canvas)
    # ------------------------------------------------------------------

    def _schedule_redraw(self, *args):
        if self._dirty:
            self._do_redraw()
            self._dirty = False

    def _do_redraw(self):
        # Clear old cells (keep grid, just remove all child widgets of grid).
        if self._grid:
            for child in self._grid.children[:]:
                self._grid.remove_widget(child)
        self._cell_widgets.clear()
        self._digit_labels.clear()
        self._pencil_labels.clear()

        if not self.givens or not self.entries:
            return  # no data → just empty grid

        # Create 81 cell widgets.
        for r in range(9):
            for c in range(9):
                # Use a Widget (not Label) for the cell fill.
                cell_widget = Widget()
                cell_widget.background_color = self._cell_fill(r, c)[:3] + (1.0,)
                cell_widget.background_normal = ''
                self._grid.add_widget(cell_widget)
                self._cell_widgets.append(cell_widget)

                # Digit label (if applicable).
                digit = self._get_display_digit(r, c)
                if digit != 0:
                    font_size = max(12, int(min(self.width, self.height) / 9 * 0.4))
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
                    )
                    self._grid.add_widget(lbl)
                    self._digit_labels.append(lbl)

        # Pencil mark labels
        if not self.pencil_marks:
            return

        font_size_th = max(8, int(min(self.width, self.height) / 9 * 0.18))

        for (r, c), marks in self.pencil_marks.items():
            if not marks:
                continue
            # Insert pencil marks as labels in the cell's widget index.
            # We need to insert them AT the cell position (index = r*9 + c).
            cell_idx = r * 9 + c
            font_th = self._font_th

            for idx, d in enumerate(sorted(marks)):
                lbl = Label(
                    text=str(d),
                    font_name=font_th,
                    font_size=font_size_th,
                    color=self.PENCIL_COLOR,
                )
                self._grid.add_widget(lbl)
                self._pencil_labels.append(lbl)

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

    # ── Fonts ──
    _font_rg = "fonts/LINESeedJP_TTF_Rg.ttf"
    _font_th = "fonts/LINESeedJP_TTF_Th.ttf"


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
