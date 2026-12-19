"""Champs de formulaire : texte, sélecteur, date."""

from datetime import date

from kivy.metrics import dp, sp
from kivy.uix.widget import Widget

from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.card import MDCard
from kivymd.uix.label import MDLabel
from kivymd.uix.menu import MDDropdownMenu
from kivymd.uix.pickers import MDDatePicker
from kivymd.uix.textfield import MDTextField

from components.theme import hex_rgba, palette
from components.ui import icon, label, truncate
from utils.dates import date_label


def text_field(app, hint, text="", password=False, input_filter=None,
               max_text_length=None, height=60, icon_left=None, **kwargs):
    pal = palette(app)
    field = MDTextField(
        hint_text=hint,
        text=str(text),
        password=password,
        mode="fill",
        size_hint_y=None,
        height=dp(height),
        font_size=sp(15),
        fill_color_normal=pal["surface"],
        fill_color_focus=pal["surface"],
        line_color_normal=pal["border"],
        line_color_focus=pal["emerald"],
        hint_text_color_normal=pal["muted"],
        hint_text_color_focus=pal["emerald"],
        text_color_normal=pal["text"],
        text_color_focus=pal["text"],
        cursor_color=pal["emerald"],
        selection_color=pal["emerald"],
        **kwargs,
    )
    if input_filter is not None:
        field.input_filter = input_filter
    if max_text_length is not None:
        field.max_text_length = max_text_length
    if icon_left:
        field.icon_left = icon_left
        field.left_icon_color_normal = pal["muted"]
        field.left_icon_color_focus = pal["emerald"]
    return field


def amount_filter(string, from_undo):
    allowed = "0123456789., "
    cleaned = "".join(ch for ch in string if ch in allowed)
    return cleaned


class SelectorField(MDCard):
    """Champ cliquable ouvrant un menu déroulant."""

    def __init__(self, app, hint, options, selected=None, on_change=None,
                 icon_left=None, **kwargs):
        pal = palette(app)
        self._app = app
        self._hint = hint
        self._on_change = on_change
        self._options = []
        for opt in options:
            if isinstance(opt, dict):
                self._options.append((opt["value"], opt["text"], opt.get("icon")))
            else:
                self._options.append((opt[0], opt[1], None))
        self._value = selected
        super().__init__(
            orientation="vertical",
            size_hint_y=None,
            height=dp(64),
            padding=[dp(14), dp(8), dp(12), dp(8)],
            spacing=dp(2),
            radius=[dp(12)] * 4,
            md_bg_color=pal["surface"],
            elevation=0,
            ripple_behavior=True,
            on_release=self._open_menu,
            **kwargs,
        )
        self.line_color_normal = pal["border"]
        self.line_color_focus = pal["emerald"]
        with self.canvas.after:
            from kivy.graphics import Color, Line
            Color(rgba=(*_rgb(pal["border"]), 1.0))
            self._border = Line(rounded_rectangle=(self.x, self.y, self.width, self.height, dp(12)), width=1)
        self.bind(pos=self._update_border, size=self._update_border)

        top = MDBoxLayout(size_hint_y=None, height=dp(18), spacing=dp(6))
        if icon_left:
            top.add_widget(icon(icon_left, pal["muted"], size=14,
                                size_hint=(None, 1), width=dp(16)))
        top.add_widget(MDLabel(
            text=hint,
            font_size=sp(11),
            theme_text_color="Custom",
            text_color=pal["muted"],
            size_hint_y=1,
            valign="middle",
            halign="left",
        ))
        self.add_widget(top)

        bottom = MDBoxLayout(size_hint_y=None, height=dp(28), spacing=dp(6))
        self._value_label = MDLabel(
            text="",
            font_size=sp(15),
            theme_text_color="Custom",
            text_color=pal["text"],
            size_hint_y=1,
            valign="middle",
            halign="left",
        )
        bottom.add_widget(self._value_label)
        bottom.add_widget(icon("menu-down", pal["muted"], size=22,
                               size_hint=(None, 1), width=dp(24)))
        self.add_widget(bottom)
        self._refresh_label()
        self._menu = None

    def _update_border(self, *args):
        self._border.rounded_rectangle = (self.x, self.y, self.width, self.height, dp(12))

    def _refresh_label(self):
        pal = palette(self._app)
        for value, text, ic in self._options:
            if value == self._value:
                self._value_label.text = text
                self._value_label.theme_text_color = "Custom"
                self._value_label.text_color = pal["text"]
                return
        if self._options:
            self._value = self._options[0][0]
            self._value_label.text = self._options[0][1]
        else:
            self._value_label.text = "—"

    @property
    def value(self):
        return self._value

    def set_value(self, value, notify=False):
        self._value = value
        self._refresh_label()
        if notify and self._on_change:
            self._on_change(value)

    def set_options(self, options, selected=None):
        self._options = []
        for opt in options:
            if isinstance(opt, dict):
                self._options.append((opt["value"], opt["text"], opt.get("icon")))
            else:
                self._options.append((opt[0], opt[1], None))
        if selected is not None:
            self._value = selected
        self._refresh_label()

    def _open_menu(self, *args):
        if not self._options:
            return
        pal = palette(self._app)
        items = []
        for value, text, ic in self._options:
            item = {
                "text": text,
                "on_release": lambda v=value: self._select(v),
            }
            if ic:
                item["leading_icon"] = ic
            items.append(item)
        self._menu = MDDropdownMenu(
            caller=self,
            items=items,
            width_mult=4,
            max_height=dp(420),
            background_color=hex_rgba(pal["surface"]),
        )
        self._menu.open()

    def _select(self, value):
        if self._menu:
            self._menu.dismiss()
            self._menu = None
        self._value = value
        self._refresh_label()
        if self._on_change:
            self._on_change(value)


def _rgb(hex_color):
    from kivy.utils import get_color_from_hex
    c = get_color_from_hex(hex_color)
    return c[0], c[1], c[2]


class DateField(MDCard):
    """Champ date ouvrant le sélecteur de date KivyMD."""

    def __init__(self, app, hint, value=None, on_change=None, minimum_date=None,
                 maximum_date=None, **kwargs):
        pal = palette(app)
        self._app = app
        self._on_change = on_change
        self._min_date = minimum_date
        self._max_date = maximum_date
        self._value = value or date.today().isoformat()
        self._picker = None
        super().__init__(
            orientation="vertical",
            size_hint_y=None,
            height=dp(64),
            padding=[dp(14), dp(8), dp(12), dp(8)],
            spacing=dp(2),
            radius=[dp(12)] * 4,
            md_bg_color=pal["surface"],
            elevation=0,
            ripple_behavior=True,
            on_release=self._open_picker,
            **kwargs,
        )
        with self.canvas.after:
            from kivy.graphics import Color, Line
            Color(rgba=(*_rgb(pal["border"]), 1.0))
            self._border = Line(rounded_rectangle=(self.x, self.y, self.width, self.height, dp(12)), width=1)
        self.bind(pos=self._update_border, size=self._update_border)
        self.add_widget(MDLabel(
            text=hint,
            font_size=sp(11),
            theme_text_color="Custom",
            text_color=pal["muted"],
            size_hint_y=None,
            height=dp(18),
            valign="middle",
            halign="left",
        ))
        row = MDBoxLayout(size_hint_y=None, height=dp(28), spacing=dp(6))
        self._value_label = MDLabel(
            text="",
            font_size=sp(15),
            theme_text_color="Custom",
            text_color=pal["text"],
            size_hint_y=1,
            valign="middle",
            halign="left",
        )
        row.add_widget(self._value_label)
        row.add_widget(icon("calendar-month-outline", pal["muted"], size=20,
                            size_hint=(None, 1), width=dp(22)))
        self.add_widget(row)
        self._refresh_label()

    def _update_border(self, *args):
        self._border.rounded_rectangle = (self.x, self.y, self.width, self.height, dp(12))

    def _refresh_label(self):
        self._value_label.text = self._display(self._value)

    @staticmethod
    def _display(iso):
        try:
            y, m, d = [int(p) for p in str(iso).split("-")]
            return date_label(date(y, m, d))
        except Exception:
            return str(iso)

    @property
    def value(self):
        return self._value

    def set_value(self, value, notify=False):
        self._value = value
        self._refresh_label()
        if notify and self._on_change:
            self._on_change(value)

    def _open_picker(self, *args):
        try:
            y, m, d = [int(p) for p in str(self._value).split("-")]
        except Exception:
            today = date.today()
            y, m, d = today.year, today.month, today.day
        picker = MDDatePicker(year=y, month=m, day=d)
        if self._min_date:
            try:
                picker.min_date = self._min_date
            except Exception:
                pass
        if self._max_date:
            try:
                picker.max_date = self._max_date
            except Exception:
                pass
        picker.bind(on_save=self._on_save)
        self._picker = picker
        picker.open()

    def _on_save(self, instance, value, date_range=None):
        if value is not None:
            self._value = value.isoformat()
            self._refresh_label()
            if self._on_change:
                self._on_change(self._value)
        self._picker = None


def field_label(app, text, **kwargs):
    pal = palette(app)
    return MDLabel(
        text=text,
        font_size=sp(12),
        bold=True,
        theme_text_color="Custom",
        text_color=pal["muted"],
        size_hint_y=None,
        height=dp(20),
        valign="middle",
        **kwargs,
    )


def field_error(app, text=""):
    pal = palette(app)
    return MDLabel(
        text=text,
        font_size=sp(11),
        theme_text_color="Custom",
        text_color=pal["red"],
        size_hint_y=None,
        height=dp(16) if text else dp(0),
        valign="middle",
        opacity=1 if text else 0,
    )


def segment_control(app, options, selected, on_change):
    """Groupe de boutons segmentés (ex. Dépense / Revenu, Sens)."""
    pal = palette(app)
    row = MDBoxLayout(size_hint_y=None, height=dp(44), spacing=dp(6))
    buttons = {}

    def select(value):
        for val, btn in buttons.items():
            active = val == value
            btn.md_bg_color = pal["emerald"] if active else pal["surface"]
            btn._label.text_color = "#FFFFFF" if active else pal["muted"]
            btn._label.bold = active
        on_change(value)

    for value, text, ic in options:
        btn = MDCard(
            orientation="horizontal",
            size_hint=(1, 1),
            radius=[dp(12)] * 4,
            md_bg_color=pal["emerald"] if value == selected else pal["surface"],
            elevation=0,
            ripple_behavior=True,
            padding=[dp(8), 0, dp(8), 0],
            spacing=dp(4),
        )
        with btn.canvas.after:
            from kivy.graphics import Color, Line
            Color(rgba=(*_rgb(pal["border"]), 1.0))
            line = Line(rounded_rectangle=(0, 0, 1, 1, dp(12)), width=1)
        btn._border = line

        def _upd(inst, *args, l=line):
            l.rounded_rectangle = (inst.x, inst.y, inst.width, inst.height, dp(12))
        btn.bind(pos=_upd, size=_upd)

        lbl = MDLabel(
            text=text,
            font_size=sp(12.5),
            bold=(value == selected),
            theme_text_color="Custom",
            text_color="#FFFFFF" if value == selected else pal["muted"],
            halign="center",
            valign="middle",
            size_hint_x=1,
        )
        if ic:
            btn.add_widget(icon(ic, "#FFFFFF" if value == selected else pal["muted"],
                                size=16, size_hint=(None, 1), width=dp(18)))
        btn.add_widget(lbl)
        btn._label = lbl

        def _make(v=value):
            return lambda *args: select(v)
        btn.on_release = _make()
        btn.ripple_behavior = True
        buttons[value] = btn
        row.add_widget(btn)
    return row
