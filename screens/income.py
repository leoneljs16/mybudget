"""Écran Revenus (et base commune pour Dépenses)."""

from datetime import date

from kivy.metrics import dp

from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.card import MDCard

from components.cards import empty_state, section_header, transaction_row
from components.theme import palette
from components.ui import label
from screens.base import BaseScreen, month_navigator
from utils.dates import add_months, month_bounds, month_label, period_bounds


class FlowScreen(BaseScreen):
    txn_type = "income"
    screen_title = "Revenus"
    total_title = "Total des revenus"
    accent_key = "emerald"
    empty_title = "Aucun revenu ce mois"
    empty_subtitle = "Ajoutez vos salaires, ventes ou autres rentrées d'argent."
    add_label = "Ajouter un revenu"

    def __init__(self, app, **kwargs):
        super().__init__(app, **kwargs)
        today = date.today()
        self._year, self._month = today.year, today.month

    def build_ui(self):
        app = self.app
        pal = palette(app)
        accent = pal[self.accent_key]
        root = MDBoxLayout(orientation="vertical", md_bg_color=pal["bg"])
        root.add_widget(self.make_toolbar(
            self.screen_title, back=True,
            actions=[("plus", lambda *a: app.open_transaction_form(tx_type=self.txn_type))],
        ))
        scroll, body = self.scroll_body(pad_top=dp(0))
        root.add_widget(scroll)

        body.add_widget(month_navigator(
            app, self._year, self._month, self._prev_month, self._next_month,
            on_today=self._today,
        ))
        start, end = month_bounds(self._year, self._month)
        rows = app.db.list_transactions(txn_type=self.txn_type, start=start, end=end)
        total = sum(int(row["amount_minor"]) for row in rows)
        count = len(rows)
        average = total // count if count else 0

        card = MDCard(
            orientation="vertical",
            size_hint_y=None,
            height=dp(108),
            padding=[dp(16), dp(13), dp(16), dp(13)],
            spacing=dp(2),
            radius=[dp(20)] * 4,
            md_bg_color=pal["surface"],
            elevation=0,
            ripple_behavior=False,
        )
        card.add_widget(label(
            app, self.total_title, size=11.5, color=pal["muted"],
            adaptive=False, size_hint_y=None, height=dp(17), valign="middle",
        ))
        card.add_widget(label(
            app, app.fmt(total), size=24, bold=True, color=accent,
            adaptive=False, size_hint_y=None, height=dp(36), valign="middle",
            max_chars=22,
        ))
        subtitle = f"{count} transaction(s)"
        if count:
            subtitle += f" · Moyenne {app.fmt(average)}"
        card.add_widget(label(
            app, subtitle, size=10.5, color=pal["muted"], adaptive=False,
            size_hint_y=None, height=dp(18), valign="middle", max_chars=48,
        ))
        body.add_widget(card)

        if rows:
            body.add_widget(section_header(app, "Transactions du mois"))
            for txn in rows:
                body.add_widget(transaction_row(
                    app, txn,
                    on_release=(lambda t=txn: app.open_transaction_form(
                        tx_type=t["type"], txn_id=t["id"]
                    )),
                ))
        else:
            body.add_widget(empty_state(
                app, "receipt-text" if self.txn_type == "expense" else "cash",
                self.empty_title, self.empty_subtitle,
                action_text=self.add_label,
                on_action=lambda: app.open_transaction_form(tx_type=self.txn_type),
                height=dp(220),
            ))
        self.set_root(root)

    def _prev_month(self):
        prev = add_months(date(self._year, self._month, 1), -1)
        self._year, self._month = prev.year, prev.month
        self.refresh()

    def _next_month(self):
        today = date.today()
        if (self._year, self._month) >= (today.year, today.month):
            return
        nxt = add_months(date(self._year, self._month, 1), 1)
        self._year, self._month = nxt.year, nxt.month
        self.refresh()

    def _today(self):
        today = date.today()
        self._year, self._month = today.year, today.month
        self.refresh()


class IncomeScreen(FlowScreen):
    name = "income"
    txn_type = "income"
    screen_title = "Revenus"
    total_title = "Total des revenus"
    accent_key = "emerald"
    empty_title = "Aucun revenu ce mois"
    empty_subtitle = "Ajoutez vos salaires, ventes ou autres rentrées d'argent."
    add_label = "Ajouter un revenu"
