"""Écran de verrouillage par code PIN (pavé numérique)."""

from kivy.clock import Clock
from kivy.metrics import dp, sp

from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.card import MDCard
from kivymd.uix.gridlayout import MDGridLayout
from kivymd.uix.scrollview import MDScrollView
from kivymd.uix.widget import MDWidget

from components.theme import palette
from components.ui import icon, label
from screens.base import BaseScreen
from utils.security import verify_pin


class LockScreen(BaseScreen):
    name = "lock"

    def __init__(self, app, **kwargs):
        super().__init__(app, **kwargs)
        self.entered = ""
        self.error = ""
        self._dots_label = None
        self._error_label = None

    def on_pre_enter(self, *args):
        self.entered = ""
        self.error = ""
        super().on_pre_enter(*args)

    def build_ui(self):
        pal = palette(self.app)
        if not self.app.settings.has_pin:
            Clock.schedule_once(lambda dt: self.app.enter_main(), 0)
            self.set_root(MDBoxLayout(md_bg_color=pal["bg"]))
            return
        root = MDBoxLayout(orientation="vertical", md_bg_color=pal["bg"])
        scroll = MDScrollView(size_hint=(1, 1), do_scroll_x=False)
        body = MDBoxLayout(
            orientation="vertical",
            size_hint_y=None,
            adaptive_height=True,
            padding=[dp(24), dp(34), dp(24), dp(24)],
            spacing=dp(10),
        )
        scroll.add_widget(body)
        root.add_widget(scroll)

        badge = MDCard(
            orientation="vertical",
            size_hint=(None, None),
            size=(dp(70), dp(70)),
            radius=[dp(35)] * 4,
            md_bg_color=pal["emerald"],
            elevation=0,
            padding=0,
            ripple_behavior=False,
        )
        badge.add_widget(icon("lock", "#FFFFFF", size=32, size_hint=(1, 1)))
        body.add_widget(self._centered(badge))
        body.add_widget(label(
            self.app, "MyBudget", size=22, bold=True, color=pal["text"],
            halign="center",
        ))
        body.add_widget(label(
            self.app, "Entrez votre code PIN pour déverrouiller", size=12,
            color=pal["muted"], halign="center",
        ))
        body.add_widget(MDWidget(size_hint_y=None, height=dp(4)))

        pin_box = MDCard(
            orientation="vertical",
            size_hint=(None, None),
            size=(dp(228), dp(54)),
            radius=[dp(16)] * 4,
            md_bg_color=pal["surface"],
            elevation=0,
            padding=[dp(12), dp(6), dp(12), dp(6)],
            ripple_behavior=False,
        )
        self._dots_label = label(
            self.app, "", size=18, color=pal["text"], halign="center",
            valign="middle", adaptive=False, size_hint=(1, 1),
        )
        pin_box.add_widget(self._dots_label)
        body.add_widget(self._centered(pin_box))

        self._error_label = label(
            self.app, "", size=11.5, color=pal["red"], halign="center",
            adaptive=False, size_hint_y=None, height=dp(20), valign="middle",
            max_chars=42,
        )
        body.add_widget(self._error_label)

        keypad = MDGridLayout(
            cols=3,
            spacing=dp(10),
            size_hint=(None, None),
            size=(dp(248), dp(278)),
            row_default_height=dp(62),
            row_force_default=True,
            col_default_width=dp(76),
            col_force_default=True,
        )
        for digit in ("1", "2", "3", "4", "5", "6", "7", "8", "9"):
            keypad.add_widget(self._key_button(digit, pal))
        keypad.add_widget(self._action_button(
            "check", self._submit, pal, filled=True,
        ))
        keypad.add_widget(self._key_button("0", pal))
        keypad.add_widget(self._action_button(
            "backspace-outline", self._backspace, pal,
        ))
        body.add_widget(self._centered(keypad))
        self._update_display()
        self.set_root(root)

    @staticmethod
    def _centered(widget):
        row = MDBoxLayout(size_hint_y=None, height=widget.height, spacing=0)
        row.add_widget(MDWidget())
        row.add_widget(widget)
        row.add_widget(MDWidget())
        return row

    def _key_button(self, digit, pal):
        btn = MDCard(
            orientation="vertical",
            size_hint=(None, None),
            size=(dp(76), dp(62)),
            radius=[dp(18)] * 4,
            md_bg_color=pal["surface"],
            elevation=0,
            padding=0,
            ripple_behavior=True,
        )
        btn.add_widget(label(
            self.app, digit, size=20, bold=True, color=pal["text"],
            halign="center", valign="middle", adaptive=False,
            size_hint=(1, 1),
        ))
        btn.on_release = lambda *args, d=digit: self._press(d)
        return btn

    def _action_button(self, icon_name, callback, pal, filled=False):
        btn = MDCard(
            orientation="vertical",
            size_hint=(None, None),
            size=(dp(76), dp(62)),
            radius=[dp(18)] * 4,
            md_bg_color=pal["emerald"] if filled else pal["surface"],
            elevation=0,
            padding=0,
            ripple_behavior=True,
        )
        btn.add_widget(icon(
            icon_name, "#FFFFFF" if filled else pal["text"], size=24,
            size_hint=(1, 1),
        ))
        btn.on_release = lambda *args: callback()
        return btn

    def _press(self, digit):
        if len(self.entered) >= 6:
            return
        self.entered += digit
        self.error = ""
        self._update_display()

    def _backspace(self):
        self.entered = self.entered[:-1]
        self.error = ""
        self._update_display()

    def _submit(self):
        if len(self.entered) < 4:
            self.error = "Le code PIN comporte 4 à 6 chiffres."
            self._update_display()
            return
        if verify_pin(self.entered, self.app.settings.pin_hash):
            self.entered = ""
            self.error = ""
            self.app.unlock_success()
            return
        self.entered = ""
        self.error = "Code PIN incorrect. Réessayez."
        self._update_display()

    def _update_display(self):
        if self._dots_label is None:
            return
        pal = palette(self.app)
        if self.entered:
            self._dots_label.text = " ".join(["●"] * len(self.entered))
            self._dots_label.font_size = sp(18)
            self._dots_label.text_color = pal["text"]
        else:
            self._dots_label.text = "Saisissez votre code"
            self._dots_label.font_size = sp(12)
            self._dots_label.text_color = pal["muted"]
        if self._error_label is not None:
            self._error_label.text = self.error
