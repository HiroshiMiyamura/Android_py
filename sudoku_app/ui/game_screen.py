"""Main play screen for the Sudoku game.

Bridges UI events to :class:`core.game_state.GameState`.
All UI is built in Python (no KV layout dependency).

Data flow (one way, explicit — the old code updated screen-level
properties but never pushed them to the board widget, which is why the
grid rendered empty):

    GameState ──_sync_board()──▶ GameScreen props ──board.push()──▶ board data ──▶ Labels

Selection flows back:  touch ──▶ SudokuBoard.selected ──▶ GameScreen.selected
"""

from __future__ import annotations

from typing import Optional

from kivy.clock import Clock
from kivy.properties import ListProperty, ObjectProperty, StringProperty
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.label import Label
from kivy.uix.screenmanager import Screen

try:
    from .widgets import FONT_BD, FONT_RG, SudokuBoard, sp
except ImportError:
    from widgets import FONT_BD, FONT_RG, SudokuBoard, sp


# ---------------------------------------------------------------------------
# GameScreen — the full play screen
# ---------------------------------------------------------------------------

class GameScreen(Screen):
    """Main game screen: board, number pad, timer, status."""

    # ── State properties (mirrored onto the board widget in _sync_board) ──
    givens = ListProperty([])
    entries = ListProperty([])
    solution = ListProperty([])
    selected = ObjectProperty(None, allownone=True)
    conflicts = ListProperty([])
    pencil_marks = ObjectProperty(None, allownone=True)
    tentative = ListProperty([])
    timer_text = StringProperty("00:00")
    status = StringProperty("")
    status_color = ListProperty([1.0, 1.0, 1.0, 1.0])

    # ── Internal state ──
    _game_state = None
    _save_manager = None
    _timer_callback = None
    _board: Optional[SudokuBoard] = None
    _tentative_mode = False   # 仮決めモード ON/OFF (UI toggle)
    _tent_btn = None          # toggle button (recolor when mode changes)
    _tent_panel = None        # framed panel (FloatLayout) around the 3 buttons
    _tent_fill = None         # dark inset fill inside the panel's border
    _tent_bar = None          # BoxLayout row holding the 3 buttons

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._build_ui()

    # ------------------------------------------------------------------
    # UI builder
    # ------------------------------------------------------------------

    def _build_ui(self):
        outer = BoxLayout(orientation="vertical", padding=6, spacing=6)

        # ── Top bar: title + timer ──
        top = BoxLayout(size_hint_y=None, height=sp(36), spacing=8)
        top.add_widget(Label(
            text="ナンプレ",
            font_name=FONT_BD,
            font_size=sp(20),
        ))
        self._timer_label = Label(
            text="00:00",
            font_size=sp(18),
            halign="right",
        )
        self.bind(timer_text=lambda i, v: setattr(self._timer_label, "text", v))
        top.add_widget(self._timer_label)
        outer.add_widget(top)

        # ── Difficulty bar ──
        diff_bar = BoxLayout(size_hint_y=None, height=sp(28), spacing=4)
        for level in ("Easy", "Normal", "Hard", "Expert"):
            btn = Button(
                text=level,
                font_size=sp(12),
                size_hint_x=0.25,
            )
            btn.bind(on_release=lambda *a, l=level.lower(): self.start_new_game(l))
            diff_bar.add_widget(btn)
        outer.add_widget(diff_bar)

        # ── Board (square, responsive) ──
        board_area = FloatLayout(size_hint=(1, 1))
        self._board = SudokuBoard(size_hint=(None, None))
        self._board.bind(selected=self._on_board_selected)
        board_area.add_widget(self._board)
        # Keep the board square and centered whenever the area resizes.
        # (size_hint=(None, None) so the parent FloatLayout doesn't
        #  overwrite the explicit square size on relayout.)
        board_area.bind(size=self._fit_board, pos=self._fit_board)
        outer.add_widget(board_area)

        # ── Tentative toolbar (仮決め / 一括確定 / 一括削除) ──
        # Framed in a bordered panel so it is obvious these three buttons are
        # the 仮決め-mode controls.  Widget-only border: a back Button fills the
        # panel with the border colour, an inset Button fills the dark panel,
        # and the button row sits on top.  (Canvas would also work here — it
        # renders fine on the real stack, see widgets.py / CLAUDE.md #9 — but
        # canvas coords are absolute and don't auto-follow the widget, whereas
        # a Button draws its own background automatically.  Layers paint back
        # to front in add order: Kivy draws index 0 on top, so first-added = back.)
        # The inset geometry is computed in _layout_tent_panel (bound to the
        # panel's pos/size) because FloatLayout leaves size_hint=(None, None)
        # children untouched.  background_normal="" is mandatory for
        # background_color to apply; Japanese labels must use FONT_RG or they
        # render as tofu on the device.
        tent_panel = FloatLayout(size_hint_y=None, height=sp(60))
        self._tent_panel = tent_panel
        # pos_hint is MANDATORY on the border layer: FloatLayout.do_layout
        # only sizes children with size_hint and only positions children with
        # pos_hint — without it the border kept its default pos (0,0) and a
        # stray amber rectangle peeked out from behind the number pad.
        tent_panel.add_widget(Button(          # back layer: amber border
            background_normal="", background_color=(0.85, 0.55, 0.12, 1.0),
            size_hint=(1, 1), pos_hint={"x": 0, "y": 0},
        ))
        self._tent_fill = Button(              # middle layer: dark panel fill
            background_normal="", background_color=(0.13, 0.14, 0.17, 1.0),
            size_hint=(None, None),
        )
        tent_panel.add_widget(self._tent_fill)
        tent_bar = BoxLayout(size_hint=(None, None), spacing=6)  # front: buttons
        self._tent_bar = tent_bar
        tent_panel.add_widget(tent_bar)

        self._tent_btn = Button(
            text="仮決め", font_name=FONT_RG, font_size=sp(14),
            size_hint_x=0.30, background_normal="",
            background_color=(0.20, 0.21, 0.25, 1.0), color=(1, 1, 1, 1),
        )
        self._tent_btn.bind(on_release=lambda *a: self._toggle_tentative())
        tent_bar.add_widget(self._tent_btn)

        confirm_btn = Button(
            text="一括確定", font_name=FONT_RG, font_size=sp(14),
            size_hint_x=0.35, background_normal="",
            background_color=(0.18, 0.50, 0.28, 1.0), color=(1, 1, 1, 1),
        )
        confirm_btn.bind(on_release=lambda *a: self._on_confirm_tentatives())
        tent_bar.add_widget(confirm_btn)

        delete_btn = Button(
            text="一括削除", font_name=FONT_RG, font_size=sp(14),
            size_hint_x=0.35, background_normal="",
            background_color=(0.60, 0.22, 0.22, 1.0), color=(1, 1, 1, 1),
        )
        delete_btn.bind(on_release=lambda *a: self._on_clear_tentatives())
        tent_bar.add_widget(delete_btn)

        tent_panel.bind(pos=self._layout_tent_panel, size=self._layout_tent_panel)
        self._layout_tent_panel()
        outer.add_widget(tent_panel)

        # ── Number pad ──
        num_pad = BoxLayout(size_hint_y=None, height=sp(52), spacing=3)
        for d in range(1, 10):
            btn = Button(text=str(d), font_size=sp(16), size_hint_x=0.10)
            btn.bind(on_release=lambda *a, dg=d: self._on_digit(str(dg)))
            num_pad.add_widget(btn)
        # font_name is mandatory on Japanese text: the Kivy default font
        # has no CJK glyphs and these three buttons used to render as tofu
        # (□□) on the device.
        erase_btn = Button(text="消去", font_name=FONT_RG, font_size=sp(12), size_hint_x=0.111)
        erase_btn.bind(on_release=lambda *a: self._on_erase())
        num_pad.add_widget(erase_btn)
        undo_btn = Button(text="戻す", font_name=FONT_RG, font_size=sp(12), size_hint_x=0.111)
        undo_btn.bind(on_release=lambda *a: self._on_undo())
        num_pad.add_widget(undo_btn)
        new_btn = Button(text="新しい", font_name=FONT_RG, font_size=sp(12), size_hint_x=0.111)
        new_btn.bind(on_release=lambda *a: self._on_new_game())
        num_pad.add_widget(new_btn)
        outer.add_widget(num_pad)

        # ── Status ──
        self._status_label = Label(
            text="", size_hint_y=None, height=sp(24),
            halign="center", font_size=sp(13), font_name=FONT_RG,
        )
        self.bind(
            status=lambda i, v: setattr(self._status_label, "text", v),
            status_color=lambda i, v: setattr(self._status_label, "color", v),
        )
        outer.add_widget(self._status_label)

        self.add_widget(outer)

    # ------------------------------------------------------------------
    # Board fit / selection mirror
    # ------------------------------------------------------------------

    def _fit_board(self, *args):
        """Board stays square: fit to the smallest area dimension."""
        area = self._board.parent
        if area is None or area.width <= 0:
            return
        s = min(area.width, area.height) * 0.98
        self._board.size = (s, s)
        self._board.center = (area.center_x, area.center_y)

    def _on_board_selected(self, instance, value):
        self.selected = value

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def on_pre_enter(self, *args):
        super().on_pre_enter(*args)
        if self._timer_callback is None:
            self._timer_callback = Clock.schedule_interval(self._update_timer, 1.0)
        self._update_timer(0)
        # Try to load a saved game.
        if self._save_manager and self._save_manager.has_save():
            saved = self._save_manager.load()
            if saved:
                try:
                    from ..core.game_state import GameState
                except ImportError:
                    from core.game_state import GameState
                self._game_state = GameState.from_dict(saved.to_dict())
                self._sync_board()
                self._set_status("前のゲームを復元しました", [0.45, 0.75, 0.45, 1.0])
                Clock.schedule_once(lambda dt: self._clear_status(), 3.0)

    def on_pre_leave(self, *args):
        super().on_pre_leave(*args)
        if self._game_state and self._save_manager:
            self._save_manager.save(self._game_state)

    # ------------------------------------------------------------------
    # Timer
    # ------------------------------------------------------------------

    def _update_timer(self, dt):
        if self._game_state:
            secs = int(self._game_state.elapsed_time)
            m, s = divmod(secs, 60)
            h, m = divmod(m, 60)
            self.timer_text = f"{h:02d}:{m:02d}:{s:02d}" if h > 0 else f"{m:02d}:{s:02d}"
        else:
            self.timer_text = "00:00"

    # ------------------------------------------------------------------
    # Status
    # ------------------------------------------------------------------

    def _set_status(self, message: str, color=None):
        self.status = message
        if color:
            self.status_color = list(color)

    def _clear_status(self):
        self.status = ""
        self.status_color = [1.0, 1.0, 1.0, 1.0]

    # ------------------------------------------------------------------
    # Board data sync (GameState → screen props → board widget)
    # ------------------------------------------------------------------

    def _sync_board(self):
        if not self._game_state:
            return
        gs = self._game_state
        self.givens = gs.givens_board
        self.entries = gs.entries
        self.solution = gs.solution_board
        self.pencil_marks = gs.pencil_marks
        self.conflicts = gs.conflicts
        self.tentative = gs.tentative

        # Push the state into the board widget.  The game state mutates
        # its lists/dicts in place (enter_digit, set_pencil, ...) and
        # Kivy's ListProperty copies values on assignment, so the board
        # takes fresh copies and re-renders explicitly — deterministic
        # regardless of Kivy version (2.3.x local / 2023.7.x APK).
        self._board.push(
            gs.givens, gs.entries, gs.solution,
            gs.pencil_marks, gs.conflicts, gs.tentative,
        )

        if gs.game_over:
            self._set_status("おめでとう！完成しました！", [0.4, 0.75, 0.4, 1.0])
        elif self.conflicts:
            self._set_status(f"競合: {len(self.conflicts)} 箇所", [0.85, 0.3, 0.3, 1.0])
        else:
            self._clear_status()

    # ------------------------------------------------------------------
    # Game management
    # ------------------------------------------------------------------

    def start_new_game(self, difficulty: str = "normal"):
        """Generate and start a new game at the given difficulty."""
        try:
            from ..core import generate
            from ..core.game_state import GameState
        except ImportError:
            from core import generate
            from core.game_state import GameState

        self._clear_board()
        puzzle, label = generate(difficulty)
        solution = self._compute_solution(puzzle)
        self._game_state = GameState(puzzle, solution, label)
        self._sync_board()
        self._set_status(f"新しいゲーム: {label.title()}")

    def _compute_solution(self, puzzle) -> list[list[int]]:
        try:
            from ..core.solver import solve
        except ImportError:
            from core.solver import solve
        flat = solve(puzzle)
        if flat is None:
            return [[0] * 9 for _ in range(9)]
        return [flat[r * 9:(r + 1) * 9] for r in range(9)]

    def _clear_board(self):
        self.givens = []
        self.entries = []
        self.solution = []
        self.pencil_marks = {}
        self.tentative = []
        self.selected = None
        self.conflicts = []
        self._board.push([], [], [], {}, [], [])
        self._board.selected = None
        if self._game_state:
            self._game_state.clear_history()
        self._clear_status()

    # ------------------------------------------------------------------
    # Interaction handlers (number pad etc.)
    # ------------------------------------------------------------------

    def _on_digit(self, digit_str: str):
        if not self._game_state or self.selected is None:
            return
        row, col = self.selected
        digit = int(digit_str)
        if self._tentative_mode:
            # 仮決めモード: input goes to the grey tentative layer.
            ok = self._game_state.enter_tentative(row, col, digit)
            if ok:
                self._sync_board()
                if self._save_manager:
                    self._save_manager.save(self._game_state)
            else:
                self._set_status("このマスには仮決めできません", [0.9, 0.6, 0.2, 1.0])
                Clock.schedule_once(lambda dt: self._clear_status(), 1.5)
            return
        ok = self._game_state.enter_digit(row, col, digit)
        if ok:
            self._sync_board()
            if self._save_manager:
                self._save_manager.save(self._game_state)
        else:
            self._set_status("無効な手です", [0.9, 0.6, 0.2, 1.0])
            Clock.schedule_once(lambda dt: self._clear_status(), 1.5)

    # ------------------------------------------------------------------
    # Tentative mode (数値仮決め)
    # ------------------------------------------------------------------

    def _toggle_tentative(self):
        """Switch 仮決めモード on/off and recolour the toggle button."""
        self._tentative_mode = not self._tentative_mode
        self._update_tent_btn()
        if self._tentative_mode:
            self._set_status("仮決めモード: 入力する数字はグレーで表示されます", [0.85, 0.55, 0.12, 1.0])
        else:
            self._set_status("仮決めモード: オフ", [0.5, 0.5, 0.5, 1.0])
        Clock.schedule_once(lambda dt: self._clear_status(), 2.0)

    def _update_tent_btn(self):
        """Amber when 仮決めモード is ON, neutral dark when OFF."""
        if self._tent_btn is None:
            return
        self._tent_btn.background_color = (
            (0.85, 0.55, 0.12, 1.0) if self._tentative_mode
            else (0.20, 0.21, 0.25, 1.0)
        )

    def _layout_tent_panel(self, *args):
        """Inset the dark fill and the button row inside the bordered panel.

        Border thickness and inner padding are proportional to the panel
        height so the frame stays visible yet always leaves room for the
        buttons — a fixed-pixel chrome would swallow the row on the small
        screens where sp() floors heights at 6px.  Bound to the panel's
        pos/size, so it re-runs on every resize (FloatLayout does not touch
        size_hint=(None, None) children, so these manual values stick).
        """
        panel = self._tent_panel
        fill = self._tent_fill
        bar = self._tent_bar
        if panel is None or fill is None or bar is None or panel.height <= 0:
            return
        b = max(2, int(panel.height * 0.09))   # amber border thickness
        p = max(2, int(panel.height * 0.11))   # dark padding inside the border
        fill.pos = (panel.x + b, panel.y + b)
        fill.size = (max(1, panel.width - 2 * b), max(1, panel.height - 2 * b))
        bar.pos = (fill.x + p, fill.y + p)
        bar.size = (max(1, fill.width - 2 * p), max(1, fill.height - 2 * p))

    def _on_confirm_tentatives(self):
        """確定: promote every tentative digit to a confirmed (blue) entry."""
        if not self._game_state:
            return
        n = self._game_state.confirm_tentatives()
        self._sync_board()
        if self._save_manager:
            self._save_manager.save(self._game_state)
        if n:
            self._set_status(f"仮決め {n} 個を確定しました", [0.20, 0.55, 0.30, 1.0])
        else:
            self._set_status("確定する仮決めがありません", [0.5, 0.5, 0.5, 1.0])
        Clock.schedule_once(lambda dt: self._clear_status(), 2.0)

    def _on_clear_tentatives(self):
        """削除: remove every tentative digit in one go."""
        if not self._game_state:
            return
        n = self._game_state.clear_tentatives()
        self._sync_board()
        if self._save_manager:
            self._save_manager.save(self._game_state)
        if n:
            self._set_status(f"仮決め {n} 個を削除しました", [0.65, 0.25, 0.25, 1.0])
        else:
            self._set_status("削除する仮決めがありません", [0.5, 0.5, 0.5, 1.0])
        Clock.schedule_once(lambda dt: self._clear_status(), 2.0)

    def _on_erase(self):
        if not self._game_state or self.selected is None:
            return
        row, col = self.selected
        self._game_state.erase(row, col)
        self._sync_board()
        if self._save_manager:
            self._save_manager.save(self._game_state)

    def _on_undo(self):
        if not self._game_state:
            return
        if self._game_state.can_undo:
            self._game_state.undo()
            self._sync_board()
            if self._save_manager:
                self._save_manager.save(self._game_state)

    def _on_new_game(self):
        diff = self._game_state.difficulty if self._game_state else "normal"
        self.start_new_game(diff)
