"""Custom Kivy widgets for the Sudoku board.

Rendering strategy (final, after the Mesa/Turnip white-screen saga):

  - 100% widget-based, **no Canvas at all**:
      * 81 :class:`Button` cells — solid ``background_color`` fills; the
        grid lines are the *spacing* of nested layouts (black board
        background shows through): thin between cells inside a 3×3 box,
        thick at box boundaries and the outer frame.
      * :class:`Label` children for digits and pencil marks.
  - Why widget-only — NOT because Canvas is broken (it isn't).  Measured
    offscreen (``glReadPixels``) on the real preview stack (zink/Turnip on
    Adreno 830): Canvas ``Rectangle`` renders perfectly and ``Line`` renders
    too (``width=1`` is faint/anti-aliased at ~50% intensity; ``width>=2`` is
    crisp).  The original blank-board bug was Canvas coords drawn off-screen
    plus a data-flow bug (state mutated in place, never pushed to the board),
    not a Canvas failure.  (Kivy has no canvas ``Text`` instruction at all, so
    digits are ``Label``-based regardless.)  We keep widget-only because
    declarative nested-GridLayout spacing + auto-resizing Buttons are *more*
    maintainable than Canvas: canvas instructions use absolute window coords
    and do NOT auto-follow a widget's pos/size, so every shape must be
    re-placed on resize.  See CLAUDE.md "Known Mistakes" #9.

The board is a :class:`FloatLayout` so the 9×9 :class:`GridLayout`
child can be sized with ``size_hint`` — a bare ``Widget`` does not size
its children, which is what left the old grid a 100×100 stub.
"""

from __future__ import annotations

from kivy.properties import ListProperty, ObjectProperty
from kivy.uix.button import Button
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label


# ---------------------------------------------------------------------------
# Palette (light board: white tiles, black grid lines)
#
# The grid lines are the gaps between tiles, so the board's background
# (a full-bleed Button behind the grid) is black; high-contrast white
# tiles make the 1-3px gaps clearly visible on the device.
# ---------------------------------------------------------------------------

_LINE = (0.05, 0.05, 0.06, 1.0)         # board background = grid lines
_TILE_A = (0.97, 0.97, 0.97, 1.0)       # even 3×3 boxes
_TILE_B = (0.90, 0.91, 0.93, 1.0)       # odd 3×3 boxes
_TILE_SEL = (0.70, 0.84, 1.00, 1.0)     # selected cell
_TILE_CONFLICT = (1.00, 0.78, 0.78, 1.0)
_GIVEN_COLOR = (0.10, 0.10, 0.12, 1.0)
_ENTRY_COLOR = (0.08, 0.42, 0.85, 1.0)
_PENCIL_COLOR = (0.45, 0.47, 0.55, 0.95)
_TENTATIVE_COLOR = (0.62, 0.64, 0.68, 1.0)   # 仮決め = light grey

# Public font paths (shared with game_screen.py — Japanese text must always
# use one of these; the Kivy default font has no CJK glyphs and renders
# tofu □ on the device).
FONT_RG = "fonts/LINESeedJP_TTF_Rg.ttf"
FONT_BD = "fonts/LINESeedJP_TTF_Bd.ttf"
FONT_TH = "fonts/LINESeedJP_TTF_Th.ttf"


# ---------------------------------------------------------------------------
# SudokuBoard — GridLayout of Button cells + Label children
# ---------------------------------------------------------------------------

class SudokuBoard(FloatLayout):
    """9×9 board built exclusively from widget children.

    Data flows one way: the game screen calls :meth:`push` with the
    current game state after every change; the board copies it and
    re-renders.  Cell selection flows the other way (touch →
    ``selected``), which the game screen mirrors.
    """

    # ── Data (pushed by GameScreen via push(); mirrored as properties
    #    for external inspection) ──
    givens = ListProperty([])
    entries = ListProperty([])
    solution = ListProperty([])
    selected = ObjectProperty(None, allownone=True)
    conflicts = ListProperty([])
    pencil_marks = ObjectProperty(None, allownone=True)
    tentative = ListProperty([])

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # Rendering data — plain Python attributes, immune to Kivy
        # property copy/dispatch semantics (the game state mutates its
        # lists in place, and Kivy ListProperty copies on assignment).
        self._data = {
            "givens": [],
            "entries": [],
            "solution": [],
            "conflicts": [],
            "pencil_marks": None,
            "tentative": [],
        }

        # Full-bleed background behind the grid: the black shows through
        # the spacing gaps between white tiles as the grid lines.  (A
        # Button is a plain widget that renders a solid background_color —
        # no Canvas.)  background_normal="" is MANDATORY: with the default
        # theme image set, background_color is ignored (kivy/uix/button.py)
        # and the tile would render the grey button texture instead of the
        # color.
        self._bg = Button(background_normal="", background_color=_LINE, size_hint=(1, 1))
        self.add_widget(self._bg)

        # Grid lines via NESTED layouts (GridLayout does not honor
        # per-child margins, so spacing is the only lever that works):
        #   outer 3×3 of boxes (spacing = thick line)
        #     └─ each box 3×3 of cells (spacing = thin line)
        # plus the black background showing around the outer edge = the
        # thick frame.  Spacing values are scaled in _on_geometry.
        self._grid = GridLayout(
            cols=3, rows=3, spacing=6,
            size_hint=(None, None),
            pos_hint={"center_x": 0.5, "center_y": 0.5},
        )
        self._boxes: list[GridLayout] = []
        for _ in range(9):
            box = GridLayout(cols=3, rows=3, spacing=2, size_hint=(1, 1))
            self._boxes.append(box)
            self._grid.add_widget(box)

        # 81 cell tiles (Buttons give us a background without any Canvas).
        # The digit/pencil Labels are children of their cell Button; a
        # Button is not a layout, so the labels' pos/size must be kept in
        # sync with the cell manually (see _sync_labels).
        self._cells: list[Button] = []
        self._digit_labels: list[Label] = []
        self._pencil_labels: list[Label] = []
        for i in range(81):
            r, c = divmod(i, 9)
            cell = Button(background_normal="", background_color=_TILE_A, size_hint=(1, 1))
            pencil = Label(
                text="", halign="center", valign="middle",
                font_name=FONT_TH, color=_PENCIL_COLOR,
            )
            digit = Label(
                text="", halign="center", valign="middle",
                font_name=FONT_RG, color=_GIVEN_COLOR,
            )
            cell.add_widget(pencil)
            cell.add_widget(digit)
            self._cells.append(cell)
            self._digit_labels.append(digit)
            self._pencil_labels.append(pencil)
            self._boxes[(r // 3) * 3 + c // 3].add_widget(cell)

            # A Button is not a layout: keep the labels glued to their
            # cell whenever the GridLayout moves/resizes it.
            def sync(*_a, _c=cell, _d=digit, _p=pencil):
                _d.pos = _c.pos
                _d.size = _c.size
                _p.pos = _c.pos
                _p.size = _c.size

            cell.bind(pos=sync, size=sync)
            sync()

        self.add_widget(self._grid)

        self.bind(
            size=self._on_geometry,
            pos=self._on_geometry,
            selected=self._redraw,
        )
        self._on_geometry()
        self._redraw()

    # ------------------------------------------------------------------
    # Touch handling
    # ------------------------------------------------------------------

    def on_touch_down(self, touch):
        if not self.collide_point(*touch.pos):
            return super().on_touch_down(touch)
        row, col = self._cell_at(touch.x, touch.y)
        if row is not None:
            self.selected = (row, col)
            return True
        return super().on_touch_down(touch)

    def _cell_at(self, x: float, y: float) -> tuple[int | None, int | None]:
        """Map window coords to (row, col); row 0 = top."""
        if self.width <= 0 or self.height <= 0:
            return None, None
        rel_x = x - self.x
        rel_y = self.y + self.height - y  # flip: 0 at top
        col = int(rel_x / (self.width / 9.0))
        row = int(rel_y / (self.height / 9.0))
        if 0 <= row < 9 and 0 <= col < 9:
            return row, col
        return None, None

    # ------------------------------------------------------------------
    # Sizing / label tracking
    # ------------------------------------------------------------------

    def _on_geometry(self, *args):
        """Scale fonts and grid-line widths to the current cell size.

        (Label positions are kept in sync by the per-cell bindings in
        ``__init__`` — the board-level handler fires before the layouts
        have re-laid-out the cells, so it must not set positions itself.)

        Grid lines: the black board background shows through the
        *spacing* of the nested layouts — thin between cells inside a
        3×3 box, thick between boxes, thick around the outer frame
        (classic sudoku emphasis).  GridLayout ignores per-child
        margins, so spacing is the only lever that works.
        """
        cell = min(self.width, self.height) / 9.0
        digit_size = max(10, int(cell * 0.45))
        pencil_size = max(7, int(cell * 0.20))
        for lbl in self._digit_labels:
            lbl.font_size = digit_size
        for lbl in self._pencil_labels:
            lbl.font_size = pencil_size

        thin = max(2.5, cell * 0.020)   # lines between cells inside a box
        thick = max(6.0, cell * 0.055)  # lines between boxes / outer frame
        for box in self._boxes:
            box.spacing = thin
        self._grid.spacing = thick

        # Inset the grid so the black background forms the outer frame.
        frame = thick
        self._grid.size = (max(1, self.width - 2 * frame),
                           max(1, self.height - 2 * frame))
        self._grid.center = (self.center_x, self.center_y)

    # ------------------------------------------------------------------
    # Redraw (widgets only)
    # ------------------------------------------------------------------

    def push(self, givens, entries, solution, pencil_marks, conflicts, tentative=None):
        """Push game data into the board and re-render.

        The game state mutates its lists/dicts in place (``enter_digit``,
        ``set_pencil``, ...) and Kivy's ``ListProperty`` copies values on
        assignment — so the data is copied into plain attributes and the
        redraw is triggered explicitly.  This is deterministic regardless
        of Kivy version (2.3.x local / 2023.7.x APK).

        *tentative* is the 9×9 board of 仮決め digits (0 = none), rendered
        in light grey.  It defaults to None so older callers keep working.
        """
        self._data = {
            "givens": [row[:] for row in givens] if givens else [],
            "entries": [row[:] for row in entries] if entries else [],
            "solution": [row[:] for row in solution] if solution else [],
            "conflicts": list(conflicts) if conflicts else [],
            "pencil_marks": {k: set(v) for k, v in (pencil_marks or {}).items()},
            "tentative": [row[:] for row in tentative] if tentative else [],
        }
        # Mirror to the public properties (external inspection only).
        self.givens = self._data["givens"]
        self.entries = self._data["entries"]
        self.solution = self._data["solution"]
        self.conflicts = self._data["conflicts"]
        self.pencil_marks = self._data["pencil_marks"]
        self.tentative = self._data["tentative"]
        self._redraw()

    def refresh(self):
        """Unconditionally re-render the board from its current data."""
        self._redraw()

    def _redraw(self, *args):
        data = self._data
        givens, entries = data["givens"], data["entries"]
        conflicts = data["conflicts"]
        marks = data["pencil_marks"] or {}
        tentative = data["tentative"]
        selected = self.selected

        for i in range(81):
            r, c = divmod(i, 9)
            cell = self._cells[i]

            # ── tile color ──
            if selected == (r, c):
                cell.background_color = _TILE_SEL
            elif (r, c) in conflicts:
                cell.background_color = _TILE_CONFLICT
            else:
                box = (r // 3 + c // 3) % 2
                cell.background_color = _TILE_A if box == 0 else _TILE_B

            # ── digit ──
            # Priority: confirmed entry > given > tentative (grey).
            digit = 0
            if entries and len(entries) > r and len(entries[0]) > c:
                digit = entries[r][c]
            is_given = False
            if digit == 0 and givens and len(givens) > r and len(givens[0]) > c:
                digit = givens[r][c]
                is_given = digit != 0
            is_tentative = False
            if digit == 0 and tentative and len(tentative) > r and len(tentative[0]) > c:
                digit = tentative[r][c]
                is_tentative = digit != 0

            dlabel = self._digit_labels[i]
            if digit:
                dlabel.text = str(digit)
                if is_given:
                    dlabel.color = _GIVEN_COLOR
                elif is_tentative:
                    dlabel.color = _TENTATIVE_COLOR
                else:
                    dlabel.color = _ENTRY_COLOR
            else:
                dlabel.text = ""

            # ── pencil marks (hidden while the cell holds a digit) ──
            plabel = self._pencil_labels[i]
            if digit == 0 and (r, c) in marks and marks[(r, c)]:
                plabel.text = self._format_marks(marks[(r, c)])
            else:
                plabel.text = ""

    @staticmethod
    def _format_marks(digits) -> str:
        """Flow sorted digits into a 3×3 text block."""
        ds = sorted(digits)
        rows = [" ".join(str(d) for d in ds[k * 3:(k + 1) * 3]) for k in range(3)]
        return "\n".join(row for row in rows if row)


# ---------------------------------------------------------------------------
# sp() helper — scale a design size to the current window width
# ---------------------------------------------------------------------------

def sp(size: float) -> int:
    """Scale from a 960px-wide design reference to the actual window."""
    from kivy.core.window import Window
    return max(6, int(size * Window.width / 960.0))
