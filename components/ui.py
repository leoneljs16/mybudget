"""Petits composants d'interface réutilisables (KivyMD)."""

from kivy.graphics import Color, RoundedRectangle
from kivy.metrics import dp, sp
from kivy.properties import NumericProperty, StringProperty
from kivy.uix.widget import Widget

from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.button import MDFillRoundFlatButton, MDFlatButton, MDIconButton
from kivymd.uix.card import MDCard
from kivymd.uix.label import MDIcon, MDLabel

from components.theme import hex_rgba, palette


def rgba(value, alpha=1.0):
    return hex_rgba(value, alpha)


def truncate(text, max_chars=40):
    text = "" if text is None else str(text)
    if max_chars and len(text) > max_chars:
        return text[: max_chars - 1].rstrip() + "…"
    return text


def label(app, text, size=13, color=None, bold=False, halign="left",
          valign="middle", max_chars=None, adaptive=True, **kwargs):
    pal = palette(app)
    content = truncate(text, max_chars) if max_chars else str(text)
    return MDLabel(
        text=content,
        font_size=sp(size),
        bold=bold,
        theme_text_color="Custom",
        text_color=color or pal["text"],
        halign=halign,
        valign=valign,
        adaptive_height=adaptive,
        **kwargs,
    )


def fixed_label(app, text, size=13, color=None, bold=False, halign="left",
                valign="middle", max_chars=None, **kwargs):
    pal = palette(app)
    content = truncate(text, max_chars) if max_chars else str(text)
    return MDLabel(
        text=content,
        font_size=sp(size),
        bold=bold,
        theme_text_color="Custom",
        text_color=color or pal["text"],
        halign=halign,
        valign=valign,
        adaptive_height=False,
        **kwargs,
    )


def icon(icon_name, color, size=22, **kwargs):
    return MDIcon(
        icon=icon_name,
        font_size=sp(size),
        theme_text_color="Custom",
        text_color=color,
        halign="center",
        valign="middle",
        **kwargs,
    )


def icon_button(icon_name, on_release, color, size=22, bg=None, **kwargs):
    kwargs.setdefault("size_hint", (None, 1))
    kwargs.setdefault("width", dp(40))
    return MDIconButton(
        icon=icon_name,
        icon_size=sp(size),
        theme_icon_color="Custom",
        icon_color=color,
        md_bg_color=bg if bg else (0, 0, 0, 0),
        on_release=lambda *args: on_release(),
        **kwargs,
    )


def card(app, bg=None, radius=18, padding=16, orientation="vertical",
         spacing=8, elevation=0, **kwargs):
    pal = palette(app)
    if isinstance(padding, (list, tuple)):
        pad = [dp(p) for p in padding]
    else:
        pad = dp(padding)
    return MDCard(
        orientation=orientation,
        md_bg_color=bg or pal["surface"],
        radius=[dp(radius)] * 4,
        padding=pad,
        spacing=dp(spacing),
        elevation=elevation,
        **kwargs,
    )


def icon_badge(icon_name, fg, bg, size=42):
    badge = MDCard(
        orientation="vertical",
        size_hint=(None, None),
        size=(dp(size), dp(size)),
        radius=[dp(size / 2)] * 4,
        md_bg_color=bg,
        elevation=0,
        padding=0,
        ripple_behavior=False,
    )
    badge.add_widget(icon(icon_name, fg, size=size * 0.48, size_hint=(1, 1)))
    return badge


def chip(app, text, fg=None, bg=None, size=10, dot=None):
    pal = palette(app)
    fg = fg or pal["chip_text"]
    bg = bg or pal["surface_alt"]
    width = dp(18 + len(str(text)) * size * 0.62 + (12 if dot else 0))
    pill = MDCard(
        orientation="horizontal",
        size_hint=(None, None),
        size=(width, dp(24)),
        radius=[dp(12)] * 4,
        md_bg_color=bg,
        elevation=0,
        padding=[dp(8), 0, dp(8), 0],
        spacing=dp(4),
        ripple_behavior=False,
    )
    if dot:
        pill.add_widget(dot_widget(dot, 7))
    pill.add_widget(label(app, text, size=size, color=fg, bold=True,
                          adaptive=False, size_hint_y=1, valign="middle",
                          halign="center", size_hint_x=1))
    return pill


class Dot(Widget):
    color = StringProperty("#00A86B")
    diameter = NumericProperty(dp(8))

    def __init__(self, color="#00A86B", diameter=8, **kwargs):
        super().__init__(**kwargs)
        self.color = color
        self.diameter = dp(diameter)
        self.size_hint = (None, None)
        self.size = (self.diameter, self.diameter)
        self.bind(pos=self._redraw, size=self._redraw, color=self._redraw)

    def _redraw(self, *args):
        self.canvas.clear()
        d = min(self.width, self.height, self.diameter)
        if d <= 0:
            return
        with self.canvas:
            Color(rgba=hex_rgba(self.color))
            x = self.x + (self.width - d) / 2
            y = self.y + (self.height - d) / 2
            # Kivy n'a pas d'Ellipse avec antialiasing intégré : un rond simple suffit.
            from kivy.graphics import Ellipse
            Ellipse(pos=(x, y), size=(d, d))


def dot_widget(color, diameter=8):
    return Dot(color=color, diameter=diameter)


def primary_button(app, text, on_release, color=None, height=48, **kwargs):
    pal = palette(app)
    return MDFillRoundFlatButton(
        text=text,
        md_bg_color=color or pal["emerald"],
        theme_text_color="Custom",
        text_color="#FFFFFF",
        font_size=sp(14),
        size_hint_y=None,
        height=dp(height),
        on_release=lambda *args: on_release(),
        **kwargs,
    )


def secondary_button(app, text, on_release, color=None, **kwargs):
    pal = palette(app)
    return MDFlatButton(
        text=text,
        theme_text_color="Custom",
        text_color=color or pal["emerald"],
        font_size=sp(13),
        on_release=lambda *args: on_release(),
        **kwargs,
    )


class _ProgressBar(Widget):
    """Barre de progression fine et arrondie (canvas Kivy)."""

    value = NumericProperty(0)
    color = StringProperty("#00A86B")
    track_color = StringProperty("#EDF1F7")

    def __init__(self, value=0, color="#00A86B", track_color="#EDF1F7", **kwargs):
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("height", dp(9))
        super().__init__(**kwargs)
        self.value = value
        self.color = color
        self.track_color = track_color
        self.bind(pos=self._redraw, size=self._redraw, value=self._redraw,
                  color=self._redraw, track_color=self._redraw)

    def _redraw(self, *args):
        self.canvas.clear()
        width, height = self.size
        if width <= 0 or height <= 0:
            return
        radius = [height / 2.0]
        pct = max(0.0, min(float(self.value) / 100.0, 1.0))
        with self.canvas:
            Color(rgba=hex_rgba(self.track_color))
            RoundedRectangle(pos=self.pos, size=(width, height), radius=radius)
            if pct > 0:
                Color(rgba=hex_rgba(self.color))
                fill = max(width * pct, height if pct < 0.03 else 0)
                RoundedRectangle(pos=self.pos, size=(min(width, fill), height), radius=radius)


def progress_bar(app, value, color=None, height=9):
    pal = palette(app)
    return _ProgressBar(
        value=max(0.0, min(float(value or 0), 100.0)),
        color=color or pal["emerald"],
        track_color=pal["surface_alt"],
        height=dp(height),
    )


def divider(app, height=1):
    pal = palette(app)
    box = MDBoxLayout(size_hint_y=None, height=dp(height), md_bg_color=pal["border"])
    return box


def spacer(height=8):
    return Widget(size_hint_y=None, height=dp(height))


def make_clickable_card(app, bg=None, radius=16, padding=14, on_release=None,
                        **kwargs):
    clickable = on_release is not None
    return MDCard(
        orientation="horizontal",
        md_bg_color=bg or palette(app)["surface"],
        radius=[dp(radius)] * 4,
        padding=dp(padding),
        spacing=dp(12),
        elevation=0,
        ripple_behavior=clickable,
        on_release=(lambda *args: on_release()) if clickable else None,
        **kwargs,
    )
