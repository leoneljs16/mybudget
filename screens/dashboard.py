"""Écran d'accueil (tableau de bord)."""

from kivy.metrics import dp, sp

from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.card import MDCard
from kivymd.uix.widget import MDWidget

from components.cards import (
    budget_card,
    empty_state,
    hero_card,
    section_header,
    stat_tile,
    transaction_row,
)
from components.charts import LineChart
from components.theme import hex_rgba, palette
from components.ui import icon, label
from screens.base import BaseScreen


class DashboardScreen(BaseScreen):
    name = "dashboard"

    def build_ui(self):
        app = self.app
        pal = palette(app)
        state = app.finance.dashboard()
        root = MDBoxLayout(orientation="vertical", md_bg_color=pal["bg"])
        root.add_widget(self.make_toolbar(
            "Accueil",
            back=False,
            actions=[("cog", lambda *a: app.go("settings"))],
        ))
        scroll, body = self.scroll_body(pad_top=dp(4))
        root.add_widget(scroll)

        body.add_widget(hero_card(app, state, on_toggle_mask=app.toggle_mask))
        body.add_widget(self._quick_actions(pal, app))

        body.add_widget(section_header(
            app, state["label"], action_text="Statistiques",
            on_action=lambda: app.go("statistics"),
        ))
        body.add_widget(self._tiles(state, pal))

        body.add_widget(section_header(
            app, "Budgets du mois", action_text="Gérer",
            on_action=lambda: app.switch_tab("budgets"),
        ))
        budget_items = state["budget"]["items"]
        if budget_items:
            for item in budget_items[:3]:
                body.add_widget(budget_card(
                    app, item,
                    on_release=(lambda i=item: app.go("budget_form", budget_id=i["id"])),
                ))
        else:
            body.add_widget(empty_state(
                app, "chart-donut", "Aucun budget ce mois",
                "Définissez des plafonds par catégorie pour maîtriser vos dépenses.",
                action_text="Créer un budget",
                on_action=lambda: app.go(
                    "budget_form", year=state["year"], month=state["month"]
                ),
                height=dp(198),
            ))

        body.add_widget(section_header(app, "Évolution du solde (6 mois)"))
        evolution = state.get("evolution") or []
        chart_card = MDCard(
            orientation="vertical",
            size_hint_y=None,
            height=dp(182),
            padding=dp(12),
            radius=[dp(18)] * 4,
            md_bg_color=pal["surface"],
            elevation=0,
            ripple_behavior=False,
        )
        chart_card.add_widget(LineChart(
            app,
            values=[item["value_minor"] for item in evolution],
            labels=[item["short_label"] for item in evolution],
            height=dp(158),
        ))
        body.add_widget(chart_card)

        body.add_widget(section_header(
            app, "Transactions récentes", action_text="Tout voir",
            on_action=lambda: app.switch_tab("transactions"),
        ))
        recent = state.get("recent") or []
        if recent:
            for txn in recent:
                body.add_widget(transaction_row(
                    app, txn,
                    on_release=(lambda t=txn: app.open_transaction_form(
                        tx_type=t["type"], txn_id=t["id"]
                    )),
                ))
        else:
            body.add_widget(empty_state(
                app, "receipt-text", "Aucune transaction",
                "Ajoutez votre première dépense ou votre premier revenu.",
                action_text="Ajouter une transaction",
                on_action=app.dialogs.add_transaction,
                height=dp(210),
            ))
        self.set_root(root)

    def _quick_actions(self, pal, app):
        row = MDBoxLayout(size_hint_y=None, height=dp(70), spacing=dp(8))
        specs = [
            ("Dépense", "minus-circle", pal["red"],
             lambda: app.open_transaction_form(tx_type="expense")),
            ("Revenu", "plus-circle", pal["emerald"],
             lambda: app.open_transaction_form(tx_type="income")),
            ("Budgets", "chart-donut", pal["blue"],
             lambda: app.switch_tab("budgets")),
            ("Épargne", "piggy-bank", pal["amber"],
             lambda: app.switch_tab("savings")),
        ]
        for title, ic, color, callback in specs:
            card = MDCard(
                orientation="vertical",
                size_hint_x=1,
                radius=[dp(16)] * 4,
                md_bg_color=pal["surface"],
                elevation=0,
                padding=[dp(2), dp(7), dp(2), dp(4)],
                spacing=dp(3),
                ripple_behavior=True,
            )
            card.on_release = lambda *args, cb=callback: cb()
            badge_row = MDBoxLayout(size_hint_y=None, height=dp(34), spacing=0)
            badge_row.add_widget(MDWidget())
            badge = MDCard(
                orientation="vertical",
                size_hint=(None, None),
                size=(dp(34), dp(34)),
                radius=[dp(17)] * 4,
                md_bg_color=hex_rgba(color, 0.26 if pal["is_dark"] else 0.14),
                elevation=0,
                padding=0,
                ripple_behavior=False,
            )
            badge.add_widget(icon(ic, color, size=19, size_hint=(1, 1)))
            badge_row.add_widget(badge)
            badge_row.add_widget(MDWidget())
            card.add_widget(badge_row)
            card.add_widget(label(
                app, title, size=9.8, bold=True, color=pal["text"],
                halign="center", adaptive=False, size_hint_y=None,
                height=dp(16), valign="middle",
            ))
            row.add_widget(card)
        return row

    def _tiles(self, state, pal):
        app = self.app
        budget = state["budget"]["totals"]
        savings = state["savings"]
        payable = state["debts"]["payable"]
        receivable = state["debts"]["receivable"]
        payable_count = len(app.db.list_debts(direction="payable", include_settled=False))
        receivable_count = len(app.db.list_debts(direction="receivable", include_settled=False))
        if budget.get("count"):
            budget_value = f"{float(budget.get('percent', 0)):.0f} %".replace(".", ",")
            budget_sub = f"{app.fmt(budget.get('spent_minor', 0))} / {app.fmt(budget.get('limit_minor', 0))}"
            budget_tint = "red" if budget.get("level") == "over" else (
                "amber" if budget.get("level") in ("warning", "danger") else "blue"
            )
        else:
            budget_value = "—"
            budget_sub = "Aucun budget défini"
            budget_tint = "blue"
        tiles = [
            stat_tile(
                app, "Budget du mois", budget_value, "chart-donut", budget_tint,
                subtitle=budget_sub,
                on_release=lambda: app.switch_tab("budgets"),
                height=dp(84),
            ),
            stat_tile(
                app, "Épargne totale", app.fmt(savings.get("total_saved_minor", 0)),
                "piggy-bank", "emerald",
                subtitle=f"{savings.get('count', 0)} objectif(s) · {savings.get('reached', 0)} atteint(s)",
                on_release=lambda: app.switch_tab("savings"),
                height=dp(84),
            ),
            stat_tile(
                app, "À rembourser", app.fmt(payable.get("remaining_minor", 0)),
                "arrow-top-right", "amber",
                subtitle=f"{payable_count} dette(s) en cours",
                on_release=lambda: app.go("debts", direction="payable"),
                height=dp(84),
            ),
            stat_tile(
                app, "À encaisser", app.fmt(receivable.get("remaining_minor", 0)),
                "arrow-bottom-left", "blue",
                subtitle=f"{receivable_count} créance(s) en cours",
                on_release=lambda: app.go("debts", direction="receivable"),
                height=dp(84),
            ),
        ]
        box = MDBoxLayout(orientation="vertical", size_hint_y=None,
                          height=dp(176), spacing=dp(8))
        row1 = MDBoxLayout(size_hint_y=None, height=dp(84), spacing=dp(8))
        row1.add_widget(tiles[0])
        row1.add_widget(tiles[1])
        row2 = MDBoxLayout(size_hint_y=None, height=dp(84), spacing=dp(8))
        row2.add_widget(tiles[2])
        row2.add_widget(tiles[3])
        box.add_widget(row1)
        box.add_widget(row2)
        return box
