"""Sudoku (ナンプレ) — Kivy Android App entry point.

Reuses the existing APP_WINDOW_SIZE hook for local preview.
"""

import os

from kivy.app import App
from kivy.core.window import Window
from kivy.lang import Builder
from kivy.resources import resource_add_path
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.screenmanager import Screen, ScreenManager, SwapTransition

# ── ローカル開発環境向けフォントパス追加 ──
# Android (APK) では fonts/ は package 内に含まれるので不要。
# ローカル起動時は repo ルートの fonts/ へ追加。
_RESOURCE_DIR = os.path.dirname(os.path.abspath(__file__))
_REPO_DIR = os.path.dirname(_RESOURCE_DIR)
_FONTS_DIR = os.path.join(_REPO_DIR, "fonts")
if os.path.isdir(_FONTS_DIR):
    resource_add_path(_FONTS_DIR)

from ui import GameScreen
from ui.widgets import SudokuBoard
from storage import SaveManager


# ── APP_WINDOW_SIZE hook (scripts/ui_preview.sh compat) ──
_APP_SIZE = os.environ.get("APP_WINDOW_SIZE", "")


def sp(size):
    """Simple sp() helper for Python-only UI."""
    from kivy.core.window import Window
    return int(size * Window.width / 960.0)  # scale from 960px reference


# ── Difficulty Selection Screen (built in Python, no KV needed) ──

class DifficultyScreen(Screen):
    """Difficulty selection screen."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._build_ui()

    def _build_ui(self):
        outer = BoxLayout(orientation="vertical", padding=20, spacing=20)
        outer.pos_hint = {"center_x": 0.5}

        title = Label(
            text="難易度を選択",
            font_name="fonts/LINESeedJP_TTF_Bd.ttf",
            font_size=sp(26),
        )
        outer.add_widget(title)

        button_layout = BoxLayout(orientation="vertical", spacing=10)
        button_layout.size_hint_y = None
        button_layout.height = button_layout.minimum_height

        for level, (jp, font) in [
            ("easy", ("ゆるしい", "LINESeedJP_TTF_Rg")),
            ("normal", ("ふつう", "LINESeedJP_TTF_Rg")),
            ("hard", ("むずかしい", "LINESeedJP_TTF_Bd")),
            ("expert", ("けんか", "LINESeedJP_TTF_Bd")),
        ]:
            btn = Button(
                text=f"{level.title()} — {jp}",
                font_name=f"fonts/{font}.ttf",
                font_size=sp(18),
                height=44,
                size_hint_y=None,
            )
            btn.bind(on_release=lambda *a, l=level: self._on_select(sm, l))
            button_layout.add_widget(btn)

        outer.add_widget(button_layout)
        self.add_widget(outer)

    def _on_select(self, sm: ScreenManager, level: str):
        sm.current = "game"
        sm.get_screen("game").start_new_game(level)


# ── Main App ──

class SudokuApp(App):
    """Main Kivy App for the Sudoku game."""

    def build(self):
        # Load KV file (GameScreen layout).
        # Try APK path first; fall back to local dev path.
        import os as _os
        kv_path = "ui/sudoku.kv"
        if not _os.path.exists(kv_path):
            kv_path = "sudoku_app/ui/sudoku.kv"
        Builder.load_file(kv_path)

        sm = ScreenManager(transition=SwapTransition())

        # ── Difficulty selection screen ──
        diff_screen = DifficultyScreen(name="difficulty")

        # ── Game screen ──
        game_screen = GameScreen(name="game")

        sm.add_widget(diff_screen)
        sm.add_widget(game_screen)

        self.root = sm

        # Set up save manager.
        self._save_manager = SaveManager(self.user_data_dir)
        game_screen._save_manager = self._save_manager

        # Apply window size from env for local preview.
        if _APP_SIZE and "x" in _APP_SIZE:
            w, h = _APP_SIZE.split("x")
            Window.size = (int(w), int(h))

        return self.root

    def on_stop(self):
        """Auto-save when app stops."""
        game_screen = self.root.screens[1]
        if game_screen._game_state and game_screen._save_manager:
            game_screen._save_manager.save(game_screen._game_state)


if __name__ == "__main__":
    SudokuApp().run()
