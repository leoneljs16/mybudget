"""Graphiques dessinés au canvas Kivy (aucune dépendance externe)."""

import math

from kivy.graphics import Color, Ellipse, Line, RoundedRectangle, Triangle
from kivy.metrics import dp, sp
from kivy.properties import StringProperty
from kivy.uix.widget import Widget

from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.label import MDLabel

from components.theme import hex_rgba, palette
from components.ui import Dot, label


def _tick_text(item, count):
    text = str(item.get("short_label") or item.get("label") or "")
    if count > 6:
        return text.split(" ")[0]
    return text


class _BarPlot(Widget):
    def __init__(self, series, income_color, expense_color, grid_color, **kwargs):
        super().__init__(**kwargs)
        self.series = list(series or [])
        self.income_color = income_color
        self.expense_color = expense_color
        self.grid_color = grid_color
        self.bind(pos=self._redraw, size=self._redraw)

    def _redraw(self, *args):
        self.canvas.clear()
        width, height = self.size
        if width <= 0 or height <= 0:
            return
        if not self.series:
            return
        values = []
        for item in self.series:
            values.append(max(int(item.get("income_minor", 0) or 0), 0))
            values.append(max(int(item.get("expense_minor", 0) or 0), 0))
        max_value = max([1] + values)
        base_y = self.y + dp(2)
        pad_top = dp(6)
        plot_h = max(height - pad_top - dp(2), dp(10))
        with self.canvas:
            Color(rgba=hex_rgba(self.grid_color, 0.7))
            for frac in (0.25, 0.5, 0.75, 1.0):
                y = base_y + plot_h * frac
                Line(points=[self.x, y, self.x + width, y], width=1)
            slot = width / float(len(self.series))
            bar_w = max(dp(4), min(dp(11), slot * 0.26))
            gap = max(dp(2), min(dp(4), slot * 0.08))
            for index, item in enumerate(self.series):
                center_x = self.x + slot * index + slot / 2.0
                for offset, (key, color) in enumerate(
                    (("income_minor", self.income_color), ("expense_minor", self.expense_color))
                ):
                    value = max(int(item.get(key, 0) or 0), 0)
                    if value <= 0:
                        continue
                    bar_h = max(plot_h * value / float(max_value), dp(2))
                    x = center_x - (bar_w * 2 + gap) / 2.0 + offset * (bar_w + gap)
                    Color(rgba=hex_rgba(color))
                    RoundedRectangle(
                        pos=(x, base_y),
                        size=(bar_w, bar_h),
                        radius=[min(bar_w / 2.0, dp(4))],
                    )


class BarChart(MDBoxLayout):
    """Diagramme à barres groupées Revenus / Dépenses."""

    def __init__(self, app, series, height=dp(168), show_legend=True,
                 legend_income="Revenus", legend_expense="Dépenses", **kwargs):
        pal = palette(app)
        series = list(series or [])
        super().__init__(
            orientation="vertical",
            size_hint_y=None,
            height=height,
            spacing=dp(6),
            **kwargs,
        )
        self.pal = pal
        if not series:
            self.add_widget(label(app, "Aucune donnée sur la période", size=12,
                                  color=pal["muted"], halign="center",
                                  valign="middle"))
            return
        used = 0
        if show_legend:
            legend = MDBoxLayout(size_hint_y=None, height=dp(18), spacing=dp(14))
            for color, text in ((pal["emerald"], legend_income), (pal["red"], legend_expense)):
                item = MDBoxLayout(size_hint=(None, 1), width=dp(96), spacing=dp(4))
                item.add_widget(MDLabel(
                    text="●",
                    font_size=sp(13),
                    theme_text_color="Custom",
                    text_color=color,
                    size_hint=(None, 1),
                    width=dp(12),
                    halign="center",
                    valign="middle",
                ))
                item.add_widget(label(app, text, size=11, color=pal["muted"],
                                      adaptive=False, size_hint_y=1, valign="middle"))
                legend.add_widget(item)
            self.add_widget(legend)
            used += dp(18) + dp(6)
        labels_h = dp(20)
        plot_h = max(height - used - labels_h - dp(6), dp(12))
        plot = _BarPlot(series, pal["emerald"], pal["red"], pal["border"],
                        size_hint_y=None, height=plot_h)
        self.add_widget(plot)
        row = MDBoxLayout(size_hint_y=None, height=labels_h, spacing=0)
        n = len(series)
        for item in series:
            cell = MDLabel(
                text=_tick_text(item, n),
                font_size=sp(9.5 if n > 6 else 10),
                theme_text_color="Custom",
                text_color=pal["muted"],
                halign="center",
                valign="middle",
                size_hint_x=1,
                shorten=True,
            )
            row.add_widget(cell)
        self.add_widget(row)


class _LinePlot(Widget):
    def __init__(self, values, line_color, dot_color, grid_color, zero_color, **kwargs):
        super().__init__(**kwargs)
        self.values = list(values or [])
        self.line_color = line_color
        self.dot_color = dot_color
        self.grid_color = grid_color
        self.zero_color = zero_color
        self.bind(pos=self._redraw, size=self._redraw)

    def _redraw(self, *args):
        self.canvas.clear()
        width, height = self.size
        if width <= 0 or height <= 0:
            return
        if not self.values:
            return
        values = [int(v or 0) for v in self.values]
        low = min([0] + values)
        high = max([0] + values)
        if high == low:
            high = low + 1
        pad_x = dp(10)
        pad_y = dp(8)
        plot_w = max(width - pad_x * 2, 1)
        plot_h = max(height - pad_y * 2, 1)
        n = len(values)

        def coords(index, value):
            if n > 1:
                x = self.x + pad_x + plot_w * index / float(n - 1)
            else:
                x = self.x + width / 2.0
            y = self.y + pad_y + (value - low) / float(high - low) * plot_h
            return x, y

        points = [coords(i, v) for i, v in enumerate(values)]
        with self.canvas:
            Color(rgba=hex_rgba(self.grid_color, 0.7))
            for frac in (0.25, 0.5, 0.75):
                gy = self.y + pad_y + plot_h * frac
                Line(points=[self.x + pad_x, gy, self.x + width - pad_x, gy], width=1)
            if low < 0 < high:
                Color(rgba=hex_rgba(self.zero_color, 0.6))
                zy = self.y + pad_y + (0 - low) / float(high - low) * plot_h
                Line(points=[self.x + pad_x, zy, self.x + width - pad_x, zy], width=1)
            if len(points) > 1:
                flat = []
                for px, py in points:
                    flat.extend([px, py])
                Color(rgba=hex_rgba(self.line_color))
                Line(points=flat, width=dp(2.2))
            dot_r = dp(3.6) if len(points) <= 6 else dp(2.6)
            for px, py in points:
                Color(rgba=hex_rgba(self.dot_color))
                Ellipse(pos=(px - dot_r, py - dot_r), size=(dot_r * 2, dot_r * 2))


class LineChart(MDBoxLayout):
    """Courbe d'évolution (ex. solde)."""

    def __init__(self, app, values, labels=None, height=dp(170),
                 line_color=None, **kwargs):
        pal = palette(app)
        values = list(values or [])
        super().__init__(
            orientation="vertical",
            size_hint_y=None,
            height=height,
            spacing=dp(6),
            **kwargs,
        )
        self.pal = pal
        if not values:
            self.add_widget(label(app, "Aucune donnée sur la période", size=12,
                                  color=pal["muted"], halign="center",
                                  valign="middle"))
            return
        color = line_color or pal["emerald"]
        labels_h = dp(20)
        plot_h = max(height - labels_h - dp(6), dp(12))
        plot = _LinePlot(
            values,
            line_color=color,
            dot_color=color,
            grid_color=pal["border"],
            zero_color=pal["red"],
            size_hint_y=None,
            height=plot_h,
        )
        self.add_widget(plot)
        row = MDBoxLayout(size_hint_y=None, height=labels_h, spacing=0)
        n = len(values)
        labels = labels or []
        for index in range(n):
            text = str(labels[index]) if index < len(labels) else ""
            if n > 6 and text:
                text = text.split(" ")[0]
            cell = MDLabel(
                text=text,
                font_size=sp(9.5 if n > 6 else 10),
                theme_text_color="Custom",
                text_color=pal["muted"],
                halign="center",
                valign="middle",
                size_hint_x=1,
                shorten=True,
            )
            row.add_widget(cell)
        self.add_widget(row)


class _PiePlot(Widget):
    def __init__(self, segments, track_color, hole_color, **kwargs):
        super().__init__(**kwargs)
        self.segments = list(segments or [])
        self.track_color = track_color
        self.hole_color = hole_color
        self.bind(pos=self._redraw, size=self._redraw)

    def _redraw(self, *args):
        self.canvas.clear()
        width, height = self.size
        if width <= 0 or height <= 0:
            return
        cx = self.x + width / 2.0
        cy = self.y + height / 2.0
        outer = min(width, height) / 2.0 - dp(2)
        inner = outer * 0.62
        total = sum(max(float(seg.get("percent", 0) or 0), 0.0) for seg in self.segments)
        with self.canvas:
            if total <= 0:
                Color(rgba=hex_rgba(self.track_color))
                Ellipse(pos=(cx - outer, cy - outer), size=(outer * 2, outer * 2))
                Color(rgba=hex_rgba(self.hole_color))
                Ellipse(pos=(cx - inner, cy - inner), size=(inner * 2, inner * 2))
                return
            angle = 90.0
            for seg in self.segments:
                pct = max(float(seg.get("percent", 0) or 0), 0.0)
                if pct <= 0:
                    continue
                sweep = 360.0 * pct / total
                steps = max(1, int(math.ceil(sweep / 4.0)))
                Color(rgba=hex_rgba(seg.get("color", self.track_color)))
                for step in range(steps):
                    a0 = math.radians(angle - sweep * step / float(steps))
                    a1 = math.radians(angle - sweep * (step + 1) / float(steps))
                    ox0, oy0 = cx + outer * math.cos(a0), cy + outer * math.sin(a0)
                    ox1, oy1 = cx + outer * math.cos(a1), cy + outer * math.sin(a1)
                    ix0, iy0 = cx + inner * math.cos(a0), cy + inner * math.sin(a0)
                    ix1, iy1 = cx + inner * math.cos(a1), cy + inner * math.sin(a1)
                    Triangle(points=[ox0, oy0, ox1, oy1, ix1, iy1])
                    Triangle(points=[ox0, oy0, ix1, iy1, ix0, iy0])
                angle -= sweep


class PieChart(MDBoxLayout):
    """Diagramme en anneau avec légende (top 5 + Autres)."""

    def __init__(self, app, segments, center_title="", center_value="",
                 height=None, max_rows=5, empty_text="Aucune donnée sur la période",
                 **kwargs):
        pal = palette(app)
        segments = [seg for seg in (segments or []) if float(seg.get("percent", 0) or 0) > 0]
        top = segments[:max_rows]
        rest = segments[max_rows:]
        legend = list(top)
        if rest:
            legend.append({
                "name": "Autres",
                "percent": sum(float(seg.get("percent", 0) or 0) for seg in rest),
                "total_minor": sum(int(seg.get("total_minor", 0) or 0) for seg in rest),
                "color": pal["muted"],
            })
        row_h = dp(30)
        rows = max(len(legend), 1)
        if height is None:
            height = max(dp(160), rows * row_h + dp(4))
        super().__init__(
            orientation="horizontal",
            size_hint_y=None,
            height=height,
            spacing=dp(14),
            **kwargs,
        )
        from kivymd.uix.floatlayout import MDFloatLayout

        pie_box = MDFloatLayout(size_hint=(None, 1), width=dp(150))
        plot = _PiePlot(segments, track_color=pal["surface_alt"], hole_color=pal["surface"])
        pie_box.add_widget(plot)
        if center_title or center_value:
            center = MDBoxLayout(
                orientation="vertical",
                size_hint=(0.58, 0.42),
                pos_hint={"center_x": 0.5, "center_y": 0.5},
                spacing=dp(0),
            )
            center.add_widget(MDLabel(
                text=center_title,
                font_size=sp(9),
                theme_text_color="Custom",
                text_color=pal["muted"],
                halign="center",
                valign="bottom",
                size_hint_y=None,
                height=dp(14),
            ))
            center.add_widget(MDLabel(
                text=center_value,
                font_size=sp(11.5),
                bold=True,
                theme_text_color="Custom",
                text_color=pal["text"],
                halign="center",
                valign="top",
                size_hint_y=None,
                height=dp(20),
            ))
            pie_box.add_widget(center)
        self.add_widget(pie_box)

        legend_box = MDBoxLayout(orientation="vertical", size_hint_x=1, spacing=dp(4))
        if not legend:
            legend_box.add_widget(label(app, empty_text, size=12,
                                        color=pal["muted"], valign="middle"))
        for seg in legend:
            row = MDBoxLayout(orientation="vertical", size_hint_y=None,
                              height=row_h, spacing=0)
            top_row = MDBoxLayout(size_hint_y=None, height=dp(16), spacing=dp(5))
            top_row.add_widget(MDLabel(
                text="●",
                font_size=sp(11),
                theme_text_color="Custom",
                text_color=seg.get("color", pal["emerald"]),
                size_hint=(None, 1),
                width=dp(10),
                halign="center",
                valign="middle",
            ))
            name = MDLabel(
                text=str(seg.get("name", "")),
                font_size=sp(11),
                theme_text_color="Custom",
                text_color=pal["text"],
                halign="left",
                valign="middle",
                size_hint_x=1,
                shorten=True,
            )
            top_row.add_widget(name)
            pct = MDLabel(
                text=f"{float(seg.get('percent', 0) or 0):.0f} %",
                font_size=sp(11),
                bold=True,
                theme_text_color="Custom",
                text_color=pal["text"],
                halign="right",
                valign="middle",
                size_hint_x=None,
                width=dp(42),
            )
            top_row.add_widget(pct)
            row.add_widget(top_row)
            amount = MDLabel(
                text=app.fmt(int(seg.get("total_minor", 0) or 0)),
                font_size=sp(9.5),
                theme_text_color="Custom",
                text_color=pal["muted"],
                halign="left",
                valign="middle",
                size_hint_y=None,
                height=dp(13),
            )
            row.add_widget(amount)
            legend_box.add_widget(row)
        self.add_widget(legend_box)
