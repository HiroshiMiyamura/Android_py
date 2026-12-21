from kivy.app import App
from kivy.uix.label import Label


class TestApp(App):
    def build(self):
        return Label(
            text="こんにちは Android！",
            font_name="fonts/LINESeedJP_TTF_Rg.ttf",
            font_size=40,
        )


if __name__ == "__main__":
    TestApp().run()
