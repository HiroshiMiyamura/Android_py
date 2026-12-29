"""Main play screen for the Sudoku game.

Bridges UI events to :class:`core.game_state.GameState`.
Builds the full UI in Python (no KV dependency for layout).
"""

from __future__ import annotations

import time
from typing import Optional, Tuple

from kivy.clock import Clock
from kivy.properties import ListProperty, ObjectProperty, StringProperty
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.screenmanager import Screen

try:
    from .widgets import SudokuBoard
except ImportError:
    from widgets import SudokuBoard


# ---------------------------------------------------------------------------
# GameScreen — the full play screen
# ---------------------------------------------------------------------------

class GameScreen(Screen):
    """Main game screen: board, number pad, timer, status.

    All UI is built in Python (no KV file needed).
    """

    # ── Bound properties (synced with KV) ──
    givens = ListProperty([])
    entries = ListProperty([])
    pencil_marks = ObjectProperty(None, allownone=True)
    solution = ListProperty([])
    selected = ObjectProperty(None, allownone=True)
    conflicts = ListProperty([])
    timer_text = StringProperty("00:00")
    status = StringProperty("")
    status_color = ListProperty([0.0, 0.0, 0.0, 1.0])
    title = StringProperty("ナンプレ")

    # Board size hint — overridden when the root layout is ready.
    board_size = ListProperty([200, 200])

    # ── Internal state ──
    _game_state = None  # type: ignore
    _save_manager = None  # type: ignore
    _timer_callback = None  # type: ignore
    _board_widget: Optional[SudokuBoard] = None

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._build_ui()

    # ------------------------------------------------------------------
    # UI builder (Python-only layout)
    # ------------------------------------------------------------------

    def _build_ui(self):
        """Build the entire UI hierarchy in Python."""
        outer = BoxLayout(orientation="vertical", padding=4, spacing=4)

        # ── Top bar: title + timer ──
        top = BoxLayout(size_hint_y=None, height=36, spacing=8)
        title_lbl = Label(
            text="ナンプレ",
            font_name="fonts/LINESeedJP_TTF_Bd.ttf",
            font_size=self._sp(18),
        )
        timer_lbl = Label(
            text="00:00",
            font_size=self._sp(16),
            halign="right",
        )
        top.add_widget(title_lbl)
        top.add_widget(timer_lbl)
        outer.add_widget(top)

        # ── Difficulty bar ──
        diff_bar = BoxLayout(size_hint_y=None, height=28, spacing=4)
        for level in ("Easy", "Normal", "Hard", "Expert"):
            btn = Button(
                text=level,
                font_size=self._sp(11),
                size_hint_x=0.25,
            )
            btn.bind(on_release=lambda *a, l=level.lower(): self.start_new_game(l))
            diff_bar.add_widget(btn)
        outer.add_widget(diff_bar)

        # ── Board container (square, centered) ──
        board_container = BoxLayout(size_hint=(None, None), size=(300, 300), pos_hint={"center_x": 0.5})
        self._board_widget = SudokuBoard(pos=(0, 0), size=(300, 300))
        board_container.add_widget(self._board_widget)
        outer.add_widget(board_container)

        # ── Number pad ──
        num_pad = BoxLayout(size_hint_y=None, height=56, spacing=3)
        for d in range(1, 10):
            btn = Button(text=str(d), font_size=self._sp(16), size_hint_x=0.111)
            btn.bind(on_release=lambda *a, dg=d: self._on_digit(str(dg)))
            num_pad.add_widget(btn)
        erase_btn = Button(text="消去", font_size=self._sp(12), size_hint_x=0.10)
        erase_btn.bind(on_release=lambda *a: self._on_erase())
        num_pad.add_widget(erase_btn)
        undo_btn = Button(text="戻す", font_size=self._sp(12), size_hint_x=0.10)
        undo_btn.bind(on_release=lambda *a: self._on_undo())
        num_pad.add_widget(undo_btn)
        new_btn = Button(text="新しい", font_size=self._sp(12), size_hint_x=0.10)
        new_btn.bind(on_release=lambda *a: self._on_new_game())
        num_pad.add_widget(new_btn)
        outer.add_widget(num_pad)

        # ── Status label ──
        status_lbl = Label(
            text="",
            size_hint_y=None,
            height=24,
            halign="center",
            font_size=self._sp(12),
        )
        outer.add_widget(status_lbl)

        self.add_widget(outer)

    def _sp(self, size):
        """Scale points for screen width."""
        from kivy.core.window import Window
        return int(size * Window.width / 960.0)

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
                self._set_status("前のゲームを復元しました", [0.3, 0.6, 0.3, 1.0])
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
        self.status_color = [0.0, 0.0, 0.0, 1.0]

    # ------------------------------------------------------------------
    # Board data sync (state → Kivy properties)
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
        if gs.game_over:
            self._set_status("恭喜！完成しました！", [0.2, 0.6, 0.2, 1.0])
        else:
            confs = gs.conflicts
            if confs:
                self._set_status(f"シバリ: {len(confs)} つの冲突", [0.8, 0.2, 0.2, 1.0])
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
        self._set_status(f"新しいゲーム: {label}")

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
        self.selected = None
        self.conflicts = []
        if self._game_state:
            self._game_state.clear_history()
        self._clear_status()

    # ------------------------------------------------------------------
    # Interaction handlers (called from UI buttons)
    # ------------------------------------------------------------------

    def _on_digit(self, digit_str: str):
        if not self._game_state or self.selected is None:
            return
        digit = int(digit_str)
        row, col = self.selected
        ok = self._game_state.enter_digit(row, col, digit)
        if ok:
            self._sync_board()
            if self._save_manager:
                self._save_manager.save(self._game_state)
        else:
            self._set_status("无效な手です", [0.8, 0.5, 0.1, 1.0])
            Clock.schedule_once(lambda dt: self._clear_status(), 1.5)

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
        if self._game_state:
            diff = self._game_state.difficulty
        else:
            diff = "normal"
        self.start_new_game(diff)
