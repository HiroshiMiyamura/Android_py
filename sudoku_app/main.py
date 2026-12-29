"""Sudoku (ナンプレ) — Kivy Android App entry point.

Layout notes (important for the APK):
  - Buildozer copies the *contents* of ``source.dir`` (sudoku_app/) to the
    package root, so ``main.py`` and ``ui/`` end up as siblings inside the
    APK.  All relative paths must therefore be resolved against ``__file__``,
    never against the CWD (the CWD is not the package root on Android).
  - Fonts live in ``sudoku_app/fonts/`` so they are inside ``source.dir``
    and actually get packaged (a repo-root ``fonts/`` would be excluded).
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

# ── フォント resource path ──
# ローカル: <repo>/sudoku_app/fonts/
# APK:    <package_root>/fonts/  (source.dir の中身が package ルートにコピーされる)
# 両候補（スクリプト自身・その親）を試し、実際に fonts/ を含む方を resource に追加する。
_HERE = os.path.dirname(os.path.abspath(__file__))
_RESOURCE_CANDIDATES = (_HERE, os.path.dirname(_HERE))
for _d in _RESOURCE_CANDIDATES:
    if os.path.isdir(os.path.join(_d, "fonts")):
        resource_add_path(_d)

from ui import GameScreen
from ui.widgets import sp
from storage import SaveManager


# ── APP_WINDOW_SIZE hook (scripts/ui_preview.sh compat) ──
_APP_SIZE = os.environ.get("APP_WINDOW_SIZE", "")


# ── Difficulty Selection Screen (built in Python, no KV needed) ──

class DifficultyScreen(Screen):
    """Difficulty selection screen."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._build_ui()

    def _build_ui(self):
        outer = BoxLayout(orientation="vertical", padding=24, spacing=12)

        # The title and the button stack stretch to fill the whole screen
        # (title ≈ 1/3 on top, buttons ≈ 2/3 below) — no more row of
        # tiny 44px buttons stranded at the bottom edge.
        title = Label(
            text="難易度を選択",
            font_name="fonts/LINESeedJP_TTF_Bd.ttf",
            font_size=sp(30),
            size_hint_y=1,
        )
        outer.add_widget(title)

        button_layout = BoxLayout(orientation="vertical", size_hint_y=1.5, spacing=14)

        for level, (jp, font) in [
            ("easy", ("かんたん", "LINESeedJP_TTF_Rg")),
            ("normal", ("ふつう", "LINESeedJP_TTF_Rg")),
            ("hard", ("むずかしい", "LINESeedJP_TTF_Bd")),
            ("expert", ("とつべつ", "LINESeedJP_TTF_Bd")),
        ]:
            btn = Button(
                text=f"{level.title()} — {jp}",
                font_name=f"fonts/{font}.ttf",
                font_size=sp(22),
                size_hint_y=1,
                background_normal="",  # mandatory for background_color to apply
                background_color=(0.15, 0.16, 0.19, 1.0),
            )
            btn.bind(on_release=lambda *a, l=level: self._on_select(l))
            button_layout.add_widget(btn)

        outer.add_widget(button_layout)
        self.add_widget(outer)

    def _on_select(self, level: str):
        self.manager.current = "game"
        self.manager.get_screen("game").start_new_game(level)


# ── Main App ──

class SudokuApp(App):
    """Main Kivy App for the Sudoku game."""

    def build(self):
        # Idempotent: Kivy 2.x run() may call build() again if a harness
        # (or a test) already built the app — never create two UI trees.
        if self.root is not None:
            return self.root

        # KV layout file (all UI is currently built in Python; the KV file
        # is a placeholder kept for future KV layouts).  Resolve it relative
        # to this file — on Android the CWD is NOT the package root, so a
        # bare relative path here used to raise FileNotFoundError and crash
        # the app at startup.  Missing file is not fatal.
        kv_path = os.path.join(_HERE, "ui", "sudoku.kv")
        if os.path.exists(kv_path):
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
