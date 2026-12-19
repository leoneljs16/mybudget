"""Écran Statistiques et analyses par période."""

from kivy.metrics import dp

from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.card import MDCard

from components.cards import (
    empty_state,
    info_banner,
    section_header,
    stat_tile,
)
from components.charts import BarChart, LineChart, PieChart
from components.theme import palette
from components.ui import label
from screens.base import BaseScreen, chips_scroller
from utils.dates import date_label
from utils.money import format_percent

PERIODS = [
    ("this_month", "Ce mois"),
    ("last_month", "Mois dernier"),
    ("3_months", "3 mois"),
    ("this_year", "Cette année"),
    ("all", "Tout"),
]


def _change_text(value):
    if value is None:
        return None
    return f"{value:+.1f} %".replace(".", ",")


class StatisticsScreen(BaseScreen):
    name = "statistics"

    def __init__(self, app, **kwargs):
        super().__init__(app, **kwargs)
        self.period = "this_month"

    def build_ui(self):
        app = self.app
        pal = palette(app)
        analysis = app.finance.period_analysis(self.period)
        root = MDBoxLayout(orientation="vertical", md_bg_color=pal["bg"])
        root.add_widget(self.make_toolbar("Statistiques", back=True))
        scroll, body = self.scroll_body(pad_top=dp(2))
        root.add_widget(scroll)

        body.add_widget(chips_scroller(
            app, PERIODS, self.period, self._on_period,
        ))

        income = int(analysis["income_minor"])
        expense = int(analysis["expense_minor"])
        savings = int(analysis["savings_minor"])
        balance = int(analysis["balance_minor"])
        rate = float(analysis["savings_rate"] or 0)
        if analysis.get("start") and analysis.get("end"):
            range_text = (
                f"{date_label(analysis['start'])} → {date_label(analysis['end'])}"
            )
        else:
            range_text = "Tout l'historique"
        body.add_widget(label(
            app, range_text, size=10.5, color=pal["muted"],
            adaptive=False, size_hint_y=None, height=dp(16), valign="middle",
        ))

        hero = MDCard(
            orientation="vertical",
            size_hint_y=None,
            height=dp(116),
            padding=[dp(16), dp(13), dp(16), dp(12)],
            spacing=dp(4),
            radius=[dp(20)] * 4,
            md_bg_color=pal["surface"],
            elevation=0,
            ripple_behavior=False,
        )
        hero.add_widget(label(
            app, "Solde de la période", size=11, color=pal["muted"],
            adaptive=False, size_hint_y=None, height=dp(16), valign="middle",
        ))
        hero.add_widget(label(
            app, app.fmt(balance, show_sign=True), size=25, bold=True,
            color=pal["emerald"] if balance >= 0 else pal["red"],
            adaptive=False, size_hint_y=None, height=dp(38), valign="middle",
            max_chars=22,
        ))
        hero.add_widget(label(
            app, f"Revenus − Dépenses − Épargne nette · "
                 f"{analysis['transaction_count']} transaction(s)",
            size=10.5, color=pal["muted"], adaptive=False, size_hint_y=None,
            height=dp(17), valign="middle",
        ))
        body.add_widget(hero)

        grid = MDBoxLayout(orientation="vertical", size_hint_y=None,
                           height=dp(176), spacing=dp(8))
        row1 = MDBoxLayout(size_hint_y=None, height=dp(84), spacing=dp(8))
        row1.add_widget(stat_tile(
            app, "Revenus", app.fmt(income), "arrow-down",
            "emerald", subtitle=_change_text(analysis.get("income_change")),
            height=dp(84),
        ))
        row1.add_widget(stat_tile(
            app, "Dépenses", app.fmt(expense), "arrow-up", "red",
            subtitle=_change_text(analysis.get("expense_change")),
            height=dp(84),
        ))
        grid.add_widget(row1)
        row2 = MDBoxLayout(size_hint_y=None, height=dp(84), spacing=dp(8))
        row2.add_widget(stat_tile(
            app, "Épargne nette", app.fmt(savings), "piggy-bank",
            "blue", subtitle=_change_text(analysis.get("savings_change")),
            height=dp(84),
        ))
        row2.add_widget(stat_tile(
            app, "Taux d'épargne", format_percent(rate, 1),
            "chart-donut", "amber",
            subtitle="Moyenne/jour : " + app.fmt(analysis["daily_average_minor"]),
            height=dp(84),
        ))
        grid.add_widget(row2)
        body.add_widget(grid)

        series = analysis.get("series") or []
        body.add_widget(section_header(
            app, "Revenus et dépenses", icon_name="chart-bar",
        ))
        if any(int(item.get("income_minor", 0)) or int(item.get("expense_minor", 0))
               for item in series):
            chart_card = MDCard(
                orientation="vertical",
                size_hint_y=None,
                adaptive_height=True,
                padding=[dp(12), dp(10), dp(12), dp(10)],
                radius=[dp(18)] * 4,
                md_bg_color=pal["surface"],
                elevation=0,
                ripple_behavior=False,
            )
            chart_card.add_widget(BarChart(app, series, height=dp(176)))
            body.add_widget(chart_card)
        else:
            body.add_widget(info_banner(
                app, "Aucun revenu ni dépense sur cette période.",
                tone="blue", icon_name="information",
            ))

        evolution = analysis.get("evolution") or []
        body.add_widget(section_header(
            app, "Évolution du solde", icon_name="chart-line",
        ))
        if evolution:
            evo_card = MDCard(
                orientation="vertical",
                size_hint_y=None,
                adaptive_height=True,
                padding=[dp(12), dp(10), dp(12), dp(10)],
                radius=[dp(18)] * 4,
                md_bg_color=pal["surface"],
                elevation=0,
                ripple_behavior=False,
            )
            evo_card.add_widget(LineChart(
                app,
                [int(item.get("value_minor", 0)) for item in evolution],
                labels=[item.get("label", "") for item in evolution],
                height=dp(168),
            ))
            body.add_widget(evo_card)
        else:
            body.add_widget(info_banner(
                app, "Pas encore d'historique à afficher.",
                tone="blue", icon_name="information",
            ))

        expense_cats = analysis.get("expense_categories") or []
        body.add_widget(section_header(
            app, "Dépenses par catégorie", icon_name="chart-donut",
        ))
        if expense_cats:
            body.add_widget(self._pie_card(
                app, pal, expense_cats, "Dépenses", app.fmt(expense),
            ))
        else:
            body.add_widget(empty_state(
                app, "chart-donut", "Aucune dépense",
                "Aucune dépense enregistrée sur cette période.",
                height=dp(150),
            ))

        income_cats = analysis.get("income_categories") or []
        body.add_widget(section_header(
            app, "Revenus par catégorie", icon_name="chart-pie",
        ))
        if income_cats:
            body.add_widget(self._pie_card(
                app, pal, income_cats, "Revenus", app.fmt(income),
            ))
        else:
            body.add_widget(empty_state(
                app, "chart-pie", "Aucun revenu",
                "Aucun revenu enregistré sur cette période.",
                height=dp(150),
            ))
        self.set_root(root)

    def _pie_card(self, app, pal, segments, center_title, center_value):
        card = MDCard(
            orientation="vertical",
            size_hint_y=None,
            adaptive_height=True,
            padding=[dp(10), dp(8), dp(12), dp(8)],
            radius=[dp(18)] * 4,
            md_bg_color=pal["surface"],
            elevation=0,
            ripple_behavior=False,
        )
        card.add_widget(PieChart(
            app, segments, center_title=center_title,
            center_value=center_value,
            empty_text="Aucune donnée sur la période",
        ))
        return card

    def _on_period(self, value):
        self.period = value
        self.refresh()
