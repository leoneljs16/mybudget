"""Écran Budgets mensuels."""

from datetime import date

from kivy.metrics import dp

from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.card import MDCard

from components.cards import budget_card, empty_state, section_header
from components.theme import level_color, level_soft, palette
from components.ui import chip, label, progress_bar, secondary_button
from screens.base import BaseScreen, month_navigator
from utils.dates import add_months, month_label


class BudgetsScreen(BaseScreen):
    name = "budgets"

    def __init__(self, app, **kwargs):
        super().__init__(app, **kwargs)
        today = date.today()
        self._year, self._month = today.year, today.month

    def build_ui(self):
        app = self.app
        pal = palette(app)
        root = MDBoxLayout(orientation="vertical", md_bg_color=pal["bg"])
        root.add_widget(self.make_toolbar(
            "Budgets", back=False,
            actions=[("plus", lambda *a: self._add_budget())],
        ))
        scroll, body = self.scroll_body(pad_top=dp(0))
        root.add_widget(scroll)

        body.add_widget(month_navigator(
            app, self._year, self._month, self._prev_month, self._next_month,
            on_today=self._today,
        ))
        data = app.finance.budget_summary(self._year, self._month)
        items = data["items"]
        totals = data["totals"]

        if items:
            body.add_widget(self._summary_card(totals, pal))
            body.add_widget(section_header(
                app, "Par catégorie",
                action_text="Ajouter",
                on_action=self._add_budget,
            ))
            for item in items:
                body.add_widget(budget_card(
                    app, item,
                    on_release=(lambda i=item: app.go("budget_form", budget_id=i["id"])),
                ))
        else:
            body.add_widget(empty_state(
                app, "chart-donut", "Aucun budget ce mois",
                "Fixez un plafond par catégorie de dépenses pour mieux "
                "maîtriser votre mois.",
                action_text="Créer un budget",
                on_action=self._add_budget,
                height=dp(212),
            ))
            prev = add_months(date(self._year, self._month, 1), -1)
            prev_items = app.db.budget_status(prev.year, prev.month)
            if prev_items:
                btn = secondary_button(
                    app,
                    f"Reprendre les budgets de {month_label(prev.year, prev.month)}",
                    self._copy_previous, color=pal["blue"],
                )
                btn.size_hint = (1, None)
                btn.height = dp(44)
                body.add_widget(btn)
        self.set_root(root)

    def _summary_card(self, totals, pal):
        app = self.app
        level = totals.get("level", "ok")
        accent = level_color(pal, level)
        percent = float(totals.get("percent", 0) or 0)
        spent = int(totals.get("spent_minor", 0) or 0)
        limit = int(totals.get("limit_minor", 0) or 0)
        remaining = int(totals.get("remaining_minor", 0) or 0)
        card = MDCard(
            orientation="vertical",
            size_hint_y=None,
            height=dp(148),
            padding=[dp(16), dp(13), dp(16), dp(13)],
            spacing=dp(5),
            radius=[dp(20)] * 4,
            md_bg_color=pal["surface"],
            elevation=0,
            ripple_behavior=False,
        )
        top = MDBoxLayout(size_hint_y=None, height=dp(24), spacing=dp(8))
        top.add_widget(label(
            app, "Budget total du mois", size=11.5, bold=True,
            color=pal["muted"], adaptive=False, size_hint=(1, 1),
            valign="middle",
        ))
        top.add_widget(chip(
            app, f"{percent:.0f} %".replace(".", ","), fg=accent,
            bg=level_soft(pal, level), size=10,
        ))
        card.add_widget(top)
        card.add_widget(label(
            app, app.fmt(spent), size=23, bold=True, color=pal["text"],
            adaptive=False, size_hint_y=None, height=dp(34), valign="middle",
            max_chars=22,
        ))
        card.add_widget(label(
            app, f"sur {app.fmt(limit)} planifiés", size=10.5,
            color=pal["muted"], adaptive=False, size_hint_y=None,
            height=dp(16), valign="middle",
        ))
        card.add_widget(progress_bar(app, min(percent, 100), color=accent, height=9))
        footer = MDBoxLayout(size_hint_y=None, height=dp(17), spacing=dp(8))
        if remaining >= 0:
            left_text, left_color = "Reste " + app.fmt(remaining), pal["muted"]
        else:
            left_text, left_color = "Dépassement " + app.fmt(-remaining), pal["red"]
        footer.add_widget(label(
            app, left_text, size=10.5, bold=remaining < 0, color=left_color,
            adaptive=False, size_hint=(1, 1), valign="middle",
        ))
        footer.add_widget(label(
            app, f"{totals.get('count', 0)} catégorie(s)", size=10.5,
            color=pal["muted"], halign="right", adaptive=False,
            size_hint=(None, 1), width=dp(116), valign="middle",
        ))
        card.add_widget(footer)
        return card

    def _add_budget(self):
        self.app.go("budget_form", year=self._year, month=self._month)

    def _prev_month(self):
        prev = add_months(date(self._year, self._month, 1), -1)
        self._year, self._month = prev.year, prev.month
        self.refresh()

    def _next_month(self):
        nxt = add_months(date(self._year, self._month, 1), 1)
        self._year, self._month = nxt.year, nxt.month
        self.refresh()

    def _today(self):
        today = date.today()
        self._year, self._month = today.year, today.month
        self.refresh()

    def _copy_previous(self):
        prev = add_months(date(self._year, self._month, 1), -1)
        items = self.app.db.budget_status(prev.year, prev.month)
        if not items:
            return
        try:
            for item in items:
                self.app.db.upsert_budget(
                    self._year, self._month, item["category_id"],
                    item["limit_minor"],
                )
        except ValueError as exc:
            self.snack(str(exc))
            return
        self.snack("Budgets repris du mois précédent.")
        self.refresh()
