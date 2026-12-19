"""Barre de navigation inférieure personnalisée (5 onglets)."""

from kivy.graphics import Color, RoundedRectangle
from kivy.metrics import dp, sp

from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.card import MDCard
from kivymd.uix.label import MDLabel

from components.theme import hex_rgba, palette
from components.ui import icon

TABS = [
    ("dashboard", "home", "Accueil"),
    ("transactions", "swap-horizontal", "Transactions"),
    ("budgets", "chart-donut", "Budgets"),
    ("savings", "piggy-bank", "Épargne"),
    ("more", "dots-horizontal", "Plus"),
]


class NavItem(MDCard):
    def __init__(self, app, name, icon_name, label_text, active, on_tab,
                 **kwargs):
        pal = palette(app)
        self._app = app
        self.name = name
        self.icon_name = icon_name
        self.label_text = label_text
        self._active = bool(active)
        self._on_tab = on_tab
        super().__init__(
            orientation="vertical",
            size_hint=(1, 1),
            md_bg_color=pal["surface"],
            radius=[0, 0, 0, 0],
            elevation=0,
            ripple_behavior=True,
            padding=[0, dp(10), 0, 0],
            spacing=dp(1),
            **kwargs,
        )
        self.bind(pos=self._update_indicator, size=self._update_indicator)
        with self.canvas.after:
            self._indicator_color = Color(rgba=hex_rgba(pal["emerald"], 0.0))
            self._indicator = RoundedRectangle(
                pos=(self.x, self.y), size=(dp(22), dp(3)), radius=[dp(2)]
            )
        self._icon = icon(icon_name, pal["emerald"], size=22,
                          adaptive_height=False, size_hint_y=None, height=dp(26))
        self._label = MDLabel(
            text=label_text,
            font_size=sp(9.5),
            theme_text_color="Custom",
            text_color=pal["muted"],
            halign="center",
            valign="middle",
            size_hint_y=None,
            height=dp(17),
            shorten=True,
        )
        self.add_widget(self._icon)
        self.add_widget(self._label)
        self.on_release = lambda *args: self._on_tab(self.name)
        self._paint(pal)

    def _update_indicator(self, *args):
        width = dp(22)
        self._indicator.pos = (self.x + (self.width - width) / 2.0,
                               self.y + self.height - dp(5))
        self._indicator.size = (width, dp(3))

    def _paint(self, pal):
        active = self._active
        self._icon.theme_text_color = "Custom"
        self._icon.text_color = pal["emerald"] if active else pal["muted"]
        self._label.font_size = sp(9.8 if active else 9.5)
        self._label.bold = active
        self._label.text_color = pal["emerald"] if active else pal["muted"]
        self._indicator_color.rgba = hex_rgba(pal["emerald"], 1.0 if active else 0.0)

    def set_active(self, active):
        self._active = bool(active)
        self._paint(palette(self._app))
        self._update_indicator()

    def apply_theme(self):
        pal = palette(self._app)
        self.md_bg_color = pal["surface"]
        self._paint(pal)


class BottomNav(MDBoxLayout):
    def __init__(self, app, active="dashboard", on_tab=None, **kwargs):
        super().__init__(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(62),
            md_bg_color=palette(app)["surface"],
            spacing=0,
            padding=0,
            **kwargs,
        )
        self._app = app
        self._on_tab = on_tab or (lambda name: None)
        self.items = {}
        self.active = active
        for name, icon_name, label_text in TABS:
            item = NavItem(app, name, icon_name, label_text,
                           active=(name == active), on_tab=self._on_tab)
            self.items[name] = item
            self.add_widget(item)

    def set_active(self, name):
        self.active = name
        for key, item in self.items.items():
            item.set_active(key == name)

    def apply_theme(self):
        pal = palette(self._app)
        self.md_bg_color = pal["surface"]
        for item in self.items.values():
            item.apply_theme()
