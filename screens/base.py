"""Socle des écrans : fond, barre d'outils, défilement, snackbars."""

from kivy.clock import Clock
from kivy.metrics import dp, sp

from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.card import MDCard
from kivymd.uix.label import MDLabel
from kivymd.uix.screen import MDScreen
from kivymd.uix.scrollview import MDScrollView
from kivymd.uix.snackbar import MDSnackbar
from kivymd.uix.toolbar import MDTopAppBar

from components.theme import hex_rgba, palette
from components.ui import icon, icon_badge, label
from utils.dates import month_label


class BaseScreen(MDScreen):
    """Écran reconstruit à chaque entrée pour refléter thème et données."""

    def __init__(self, app, **kwargs):
        super().__init__(**kwargs)
        self.app = app
        self._root = None
        self._pending = []
        self.bind(size=self._sync_root, pos=self._sync_root)

    def _sync_root(self, *args):
        if self._root is not None:
            self._root.pos = self.pos
            self._root.size = self.size

    def set_root(self, widget):
        self._root = widget
        self.add_widget(widget)
        self._sync_root()

    def on_pre_enter(self, *args):
        self.refresh()

    def refresh(self):
        self._cancel_pending()
        self.clear_widgets()
        self._root = None
        pal = palette(self.app)
        self.md_bg_color = pal["bg"]
        self.build_ui()

    def build_ui(self):
        raise NotImplementedError

    def _cancel_pending(self):
        for trigger in getattr(self, "_pending", []):
            try:
                Clock.unschedule(trigger)
            except Exception:
                pass
        self._pending = []

    def schedule(self, callback, timeout=0):
        def _run(dt):
            try:
                callback()
            finally:
                if trigger in self._pending:
                    self._pending.remove(trigger)

        trigger = Clock.schedule_once(_run, timeout)
        self._pending.append(trigger)
        return trigger

    def rebuild_soon(self):
        self.schedule(self.refresh, 0)

    # ------------------------------------------------------------------
    def make_toolbar(self, title, back=True, actions=None):
        pal = palette(self.app)
        left = [["chevron-left", lambda *a: self.app.back()]] if back else []
        right = [[name, callback] for name, callback in (actions or [])]
        toolbar = MDTopAppBar(
            title=title,
            anchor_title="left",
            md_bg_color=pal["bg"],
            specific_text_color=pal["text"],
            icon_color=hex_rgba(pal["text"]),
            elevation=0,
            left_action_items=left,
            right_action_items=right,
        )
        return toolbar

    def scroll_body(self, pad_top=dp(6), pad_bottom=dp(24),
                    spacing=dp(12), horizontal_pad=dp(16)):
        scroll = MDScrollView(size_hint=(1, 1), do_scroll_x=False)
        body = MDBoxLayout(
            orientation="vertical",
            size_hint_y=None,
            adaptive_height=True,
            padding=[horizontal_pad, pad_top, horizontal_pad, pad_bottom],
            spacing=spacing,
        )
        scroll.add_widget(body)
        return scroll, body

    def snack(self, text, duration=2.4):
        bar = MDSnackbar(
            duration=duration,
            size_hint_x=0.92,
            y=dp(78),
            padding=[dp(16), dp(10), dp(16), dp(10)],
            radius=[dp(12)] * 4,
            md_bg_color="#12264D",
        )
        bar.add_widget(MDLabel(
            text=str(text),
            font_size=sp(12.5),
            theme_text_color="Custom",
            text_color="#FFFFFF",
            halign="left",
            valign="middle",
            adaptive_height=True,
        ))
        bar.open()
        return bar


def filter_chip(app, text, active, on_release, height=34):
    pal = palette(app)
    width = dp(22 + len(str(text)) * 7.0)
    chip = MDCard(
        orientation="horizontal",
        size_hint=(None, None),
        size=(width, dp(height)),
        radius=[dp(height / 2.0)] * 4,
        md_bg_color=pal["emerald"] if active else pal["surface"],
        elevation=0,
        padding=[dp(10), 0, dp(10), 0],
        ripple_behavior=True,
    )
    chip.add_widget(label(
        app, text, size=11, bold=active,
        color="#FFFFFF" if active else pal["muted"],
        adaptive=False, size_hint=(1, 1), valign="middle", halign="center",
    ))
    chip.on_release = lambda *args: on_release()
    return chip


def chips_scroller(app, options, selected, on_select, height=38):
    """Rangee horizontale defilante de puces de filtre."""
    pal = palette(app)
    scroll = MDScrollView(
        size_hint_y=None,
        height=dp(height),
        do_scroll_y=False,
        do_scroll_x=True,
        bar_width=0,
    )
    inner = MDBoxLayout(
        orientation="horizontal",
        size_hint_y=None,
        height=dp(height),
        spacing=dp(6),
        adaptive_width=True,
        padding=[0, dp(2), 0, dp(2)],
    )
    for value, text in options:
        inner.add_widget(filter_chip(
            app, text, selected == value,
            (lambda v=value: on_select(v)),
        ))
    scroll.add_widget(inner)
    return scroll


def nav_row(app, icon_name, title, subtitle, tint, on_release,
            trailing=None):
    pal = palette(app)
    accent = {
        "emerald": pal["emerald"], "blue": pal["blue"], "amber": pal["amber"],
        "red": pal["red"], "navy": pal["navy"], "muted": pal["muted"],
    }.get(tint, pal["emerald"])
    row = MDCard(
        orientation="horizontal",
        size_hint_y=None,
        height=dp(64),
        padding=[dp(12), dp(9), dp(8), dp(9)],
        spacing=dp(10),
        radius=[dp(16)] * 4,
        md_bg_color=pal["surface"],
        elevation=0,
        ripple_behavior=True,
    )
    row.on_release = lambda *args: on_release()
    row.add_widget(icon_badge(
        icon_name, accent,
        hex_rgba(accent, 0.26 if pal["is_dark"] else 0.14), size=38,
    ))
    body = MDBoxLayout(orientation="vertical", size_hint_x=1, spacing=dp(1))
    body.add_widget(label(
        app, title, size=12.5, bold=True, adaptive=False, size_hint_y=None,
        height=dp(19), valign="middle", max_chars=26,
    ))
    if subtitle:
        body.add_widget(label(
            app, subtitle, size=10, color=pal["muted"], adaptive=False,
            size_hint_y=None, height=dp(16), valign="middle", max_chars=38,
        ))
    row.add_widget(body)
    if trailing:
        row.add_widget(label(
            app, trailing, size=10.5, color=pal["muted"], halign="right",
            adaptive=False, size_hint=(None, 1), width=dp(70), valign="middle",
            max_chars=10,
        ))
    row.add_widget(icon("chevron-right", pal["muted"], size=20,
                        size_hint=(None, 1), width=dp(20)))
    return row


def switch_row(app, title, subtitle, active, on_change, height=56,
               disabled=False):
    pal = palette(app)
    from kivymd.uix.selectioncontrol import MDSwitch

    row = MDCard(
        orientation="horizontal",
        size_hint_y=None,
        height=dp(height),
        padding=[dp(14), dp(8), dp(10), dp(8)],
        spacing=dp(8),
        radius=[dp(16)] * 4,
        md_bg_color=pal["surface"],
        elevation=0,
    )
    body = MDBoxLayout(orientation="vertical", size_hint_x=1, spacing=dp(0))
    body.add_widget(label(
        app, title, size=12.5, bold=False, adaptive=False,
        size_hint_y=None, height=dp(19), valign="middle", max_chars=30,
    ))
    if subtitle:
        body.add_widget(label(
            app, subtitle, size=9.5, color=pal["muted"], adaptive=False,
            size_hint_y=None, height=dp(15), valign="middle", max_chars=42,
        ))
    row.add_widget(body)
    switch = MDSwitch(active=bool(active), pos_hint={"center_y": 0.5})
    switch.size_hint = (None, 1)
    switch.width = dp(40)
    if disabled:
        switch.disabled = True
        switch.opacity = 0.5
    switch.bind(active=lambda inst, value: on_change(bool(value)))
    row.add_widget(switch)
    return row


def month_navigator(app, year, month, on_prev, on_next, on_today=None):
    pal = palette(app)
    row = MDBoxLayout(size_hint_y=None, height=dp(42), spacing=dp(6))
    from components.ui import icon_button
    row.add_widget(icon_button(
        "chevron-left", on_prev, pal["text"], size=24, width=dp(40),
    ))
    row.add_widget(label(
        app, month_label(year, month), size=14.5, bold=True, halign="center",
        adaptive=False, size_hint=(1, 1), valign="middle",
    ))
    if on_today is not None:
        row.add_widget(icon_button(
            "calendar-today", on_today, pal["emerald"], size=19, width=dp(36),
        ))
    row.add_widget(icon_button(
        "chevron-right", on_next, pal["text"], size=24, width=dp(40),
    ))
    return row
