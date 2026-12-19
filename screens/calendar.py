"""Calendrier financier mensuel."""

from datetime import date

from kivy.metrics import dp

from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.card import MDCard
from kivymd.uix.gridlayout import MDGridLayout

from components.cards import info_banner, section_header
from components.theme import hex_rgba, palette
from components.ui import icon_badge, label
from screens.base import BaseScreen, month_navigator
from utils.dates import (
    DAYS_SHORT_FR,
    add_months,
    date_label,
    month_calendar_weeks,
    parse_date,
    today,
    weekday_label,
)


class CalendarScreen(BaseScreen):
    name = "calendar"

    def __init__(self, app, **kwargs):
        super().__init__(app, **kwargs)
        ref = today()
        self._year, self._month = ref.year, ref.month
        self._selected = ref.isoformat()

    def build_ui(self):
        app = self.app
        pal = palette(app)
        root = MDBoxLayout(orientation="vertical", md_bg_color=pal["bg"])
        root.add_widget(self.make_toolbar("Calendrier", back=True))
        scroll, body = self.scroll_body(pad_top=dp(0))
        root.add_widget(scroll)

        body.add_widget(month_navigator(
            app, self._year, self._month, self._prev_month, self._next_month,
            on_today=self._today,
        ))
        events_map = app.finance.calendar_events(self._year, self._month)

        weekdays = MDGridLayout(
            cols=7, spacing=dp(4), size_hint_y=None, height=dp(22),
            row_default_height=dp(22), row_force_default=True,
            padding=0,
        )
        for day_name in DAYS_SHORT_FR:
            weekdays.add_widget(label(
                app, day_name, size=10.5, bold=True, color=pal["muted"],
                halign="center", adaptive=False, size_hint=(1, 1),
                valign="middle",
            ))
        body.add_widget(weekdays)

        weeks = month_calendar_weeks(self._year, self._month, first_weekday=0)
        grid = MDGridLayout(
            cols=7, spacing=dp(4), size_hint_y=None,
            row_default_height=dp(54), row_force_default=True,
            adaptive_height=True, padding=0,
        )
        today_iso = today().isoformat()
        for week in weeks:
            for day in week:
                if day.month != self._month:
                    grid.add_widget(MDBoxLayout())
                    continue
                iso = day.isoformat()
                day_events = events_map.get(iso, [])
                selected = iso == self._selected
                is_today = iso == today_iso
                if selected:
                    bg = pal["emerald"]
                elif is_today:
                    bg = hex_rgba(pal["emerald"], 0.24 if pal["is_dark"] else 0.14)
                else:
                    bg = pal["surface"]
                cell = MDCard(
                    orientation="vertical",
                    radius=[dp(13)] * 4,
                    md_bg_color=bg,
                    elevation=0,
                    padding=[dp(2), dp(4), dp(2), dp(4)],
                    spacing=0,
                    ripple_behavior=True,
                )
                text_color = "#FFFFFF" if selected else pal["text"]
                cell.add_widget(label(
                    app, str(day.day), size=12.5, bold=is_today or selected,
                    color=text_color, halign="center", adaptive=False,
                    size_hint_y=None, height=dp(20), valign="middle",
                ))
                if day_events:
                    colors = [e.get("color", "#10B981") for e in day_events]
                    dot_color = "#FFFFFF" if selected else colors[0]
                    cell.add_widget(label(
                        app, "●" * min(len(day_events), 3), size=7.5,
                        color=dot_color, halign="center", adaptive=False,
                        size_hint_y=None, height=dp(12), valign="middle",
                    ))
                cell.on_release = (lambda d=iso: self._select(d))
                grid.add_widget(cell)
        body.add_widget(grid)

        if self._selected:
            sel = parse_date(self._selected)
            body.add_widget(section_header(
                app,
                f"{weekday_label(sel, short=False)} {date_label(sel)}",
                icon_name="calendar",
            ))
            day_events = events_map.get(self._selected, [])
            if not day_events:
                body.add_widget(info_banner(
                    app, "Aucun mouvement ni échéance ce jour-là.",
                    tone="blue", icon_name="information",
                ))
            else:
                for event in day_events:
                    body.add_widget(self._event_row(event, pal))

        month_count = sum(
            1 for day, items in events_map.items() for e in items
            if e.get("kind") in ("income", "expense")
        )
        body.add_widget(label(
            app, f"{month_count} transaction(s) enregistrée(s) ce mois",
            size=10.5, color=pal["muted"], halign="center",
            adaptive=False, size_hint_y=None, height=dp(22), valign="middle",
        ))
        self.set_root(root)

    def _event_row(self, event, pal):
        app = self.app
        color = event.get("color") or pal["emerald"]
        row = MDCard(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(58),
            padding=[dp(10), dp(8), dp(10), dp(8)],
            spacing=dp(9),
            radius=[dp(15)] * 4,
            md_bg_color=pal["surface"],
            elevation=0,
            ripple_behavior=False,
        )
        row.add_widget(icon_badge(
            event.get("icon") or "receipt-text", color,
            hex_rgba(color, 0.24 if pal["is_dark"] else 0.14), size=34,
        ))
        middle = MDBoxLayout(orientation="vertical", size_hint_x=1, spacing=dp(1))
        middle.add_widget(label(
            app, event.get("title") or "", size=11.5, bold=True,
            adaptive=False, size_hint_y=None, height=dp(17), valign="middle",
            max_chars=26,
        ))
        subtitle = event.get("subtitle") or ""
        if event.get("projected"):
            subtitle += " · Prévu"
        middle.add_widget(label(
            app, subtitle, size=9.5, color=pal["muted"], adaptive=False,
            size_hint_y=None, height=dp(15), valign="middle", max_chars=32,
        ))
        row.add_widget(middle)
        signed = int(event.get("signed_minor", 0) or 0)
        amount = int(event.get("amount_minor", 0) or 0)
        if signed > 0:
            text, amount_color = app.fmt(signed, show_sign=True), pal["emerald"]
        elif signed < 0:
            text, amount_color = app.fmt(signed, show_sign=True), pal["red"]
        else:
            text, amount_color = app.fmt(amount), pal["blue"]
        row.add_widget(label(
            app, text, size=11, bold=True, color=amount_color, halign="right",
            adaptive=False, size_hint=(None, 1), width=dp(100), valign="middle",
            max_chars=17,
        ))
        return row

    def _select(self, iso):
        self._selected = iso
        self.refresh()

    def _prev_month(self):
        prev = add_months(date(self._year, self._month, 1), -1)
        self._year, self._month = prev.year, prev.month
        self._selected = prev.replace(day=1).isoformat()
        self.refresh()

    def _next_month(self):
        nxt = add_months(date(self._year, self._month, 1), 1)
        self._year, self._month = nxt.year, nxt.month
        self._selected = nxt.replace(day=1).isoformat()
        self.refresh()

    def _today(self):
        ref = today()
        self._year, self._month = ref.year, ref.month
        self._selected = ref.isoformat()
        self.refresh()
