import os
from kivy.app import App
from kivy.uix.label import Label


# APP_WINDOW_SIZE で画面サイズを制御（例: "448x1158"）
# scripts/ui_preview.sh で自動的に設定される
_APP_SIZE = os.environ.get("APP_WINDOW_SIZE", "")


class TestApp(App):
    def build(self):
        return Label(
            text="こんにちは Android！",
            font_name="sudoku_app/fonts/LINESeedJP_TTF_Rg.ttf",
            font_size=40,
        )

    def on_start(self):
        if _APP_SIZE and "x" in _APP_SIZE:
            w, h = _APP_SIZE.split("x")
            self.root.width = int(w)
            self.root.height = int(h)


if __name__ == "__main__":
    TestApp().run()
