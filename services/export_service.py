"""Exports CSV et PDF des données MyBudget (100 % hors ligne)."""

import csv
import os
from datetime import datetime

from services.pdf_report import (
    PDF_EMERALD,
    PDF_MUTED,
    PDF_NAVY,
    PDF_RED,
    PDF_TEXT,
    ReportBuilder,
)
from utils.dates import date_label, month_bounds, month_label
from utils.money import (
    currency_info,
    format_amount,
    format_percent,
    percent,
    units_to_decimal,
)


class ExportService:
    def __init__(self, db, finance, output_dir):
        self.db = db
        self.finance = finance
        self.output_dir = output_dir
        os.makedirs(self.output_dir, exist_ok=True)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _currency(self):
        return self.db.get_setting("currency", "MGA") or "MGA"

    def _money(self, minor):
        return format_amount(int(minor), self._currency(), masked=False)

    def _plain_amount(self, minor):
        currency = self._currency()
        decimals = currency_info(currency)["decimals"]
        value = units_to_decimal(int(minor), currency)
        return f"{value:.{decimals}f}".replace(".", ",")

    def _path(self, filename):
        os.makedirs(self.output_dir, exist_ok=True)
        return os.path.join(self.output_dir, filename)

    # ------------------------------------------------------------------
    # CSV
    # ------------------------------------------------------------------
    def export_transactions_csv(self, start=None, end=None, txn_type=None,
                                path=None):
        rows = self.db.list_transactions(txn_type=txn_type, start=start, end=end)
        if path is None:
            if start and end:
                filename = f"mybudget_transactions_{start}_{end}.csv"
            else:
                filename = "mybudget_transactions.csv"
            path = self._path(filename)
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        currency = self._currency()
        with open(path, "w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.writer(handle, delimiter=";", lineterminator="\n")
            writer.writerow([
                "Date", "Type", "Catégorie", "Description", "Mode de réception",
                "Note", "Montant", "Devise", "Source",
            ])
            for row in rows:
                writer.writerow([
                    row["date"],
                    "Revenu" if row["type"] == "income" else "Dépense",
                    row["category_name"],
                    row["description"],
                    row["payment_method"],
                    row["note"],
                    self._plain_amount(row["amount_minor"]),
                    currency,
                    "Récurrente" if row["recurring_id"] else "Manuelle",
                ])
        return path

    def export_month_csv(self, year, month, path=None):
        start, end = month_bounds(year, month)
        if path is None:
            path = self._path(f"mybudget_transactions_{int(year):04d}-{int(month):02d}.csv")
        return self.export_transactions_csv(start, end, path=path)

    def export_year_csv(self, year, path=None):
        start, end = f"{int(year):04d}-01-01", f"{int(year):04d}-12-31"
        if path is None:
            path = self._path(f"mybudget_transactions_{int(year):04d}.csv")
        return self.export_transactions_csv(start, end, path=path)

    # ------------------------------------------------------------------
    # PDF mensuel
    # ------------------------------------------------------------------
    def export_month_pdf(self, year, month, path=None):
        year, month = int(year), int(month)
        start, end = month_bounds(year, month)
        label = month_label(year, month)
        if path is None:
            path = self._path(f"mybudget_rapport_{year:04d}-{month:02d}.pdf")
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        summary = self.finance.month_summary(year, month)
        budget = self.finance.budget_summary(year, month)
        savings = self.finance.savings_overview()
        expenses = self.finance.category_breakdown("expense", start, end)
        incomes = self.finance.category_breakdown("income", start, end)
        transactions = self.db.list_transactions(start=start, end=end)
        payable = self.db.debt_totals("payable")
        receivable = self.db.debt_totals("receivable")
        currency = self._currency()

        report = ReportBuilder(
            "Rapport mensuel", label,
            footer=f"Rapport mensuel - {label} - Devise {currency}",
        )

        report.heading("Synthèse du mois")
        report.key_values([
            ("Revenus du mois", self._money(summary["income_minor"]), PDF_EMERALD),
            ("Dépenses du mois", self._money(summary["expense_minor"]), PDF_RED),
            ("Épargne nette du mois", self._money(summary["savings_minor"])),
            ("Taux d'épargne", format_percent(summary["savings_rate"], 1)),
            ("Solde du mois", self._money(summary["month_balance_minor"])),
            ("Solde total disponible", self._money(self.finance.total_available())),
            ("Dépense moyenne par jour", self._money(summary["daily_average_minor"])),
            ("Nombre de transactions", str(summary["transaction_count"])),
        ])

        report.heading("Dépenses par catégorie")
        report.table(
            ["Catégorie", "Montant", "Part"],
            [[row["name"], self._money(row["total_minor"]),
              format_percent(row["percent"], 1)] for row in expenses],
            widths=[280, 140, 70], align_right=[False, True, True],
        )

        report.heading("Revenus par catégorie")
        report.table(
            ["Catégorie", "Montant", "Part"],
            [[row["name"], self._money(row["total_minor"]),
              format_percent(row["percent"], 1)] for row in incomes],
            widths=[280, 140, 70], align_right=[False, True, True],
        )

        report.heading("Budgets du mois")
        budget_rows = [
            [item["category_name"], self._money(item["limit_minor"]),
             self._money(item["spent_minor"]), self._money(item["remaining_minor"]),
             format_percent(item["percent"], 0)]
            for item in budget["items"]
        ]
        if budget_rows:
            report.table(
                ["Catégorie", "Plafond", "Consommé", "Restant", "%"],
                budget_rows, widths=[145, 95, 95, 95, 55],
                align_right=[False, True, True, True, True],
            )
            totals = budget["totals"]
            report.paragraph(
                f"Total budgets : {self._money(totals['spent_minor'])} consommés sur "
                f"{self._money(totals['limit_minor'])} "
                f"({format_percent(totals['percent'], 0)}) - reste "
                f"{self._money(totals['remaining_minor'])}.",
                size=9, color=PDF_NAVY, bold=True,
            )
        else:
            report.paragraph("Aucun budget défini pour ce mois.", color=PDF_MUTED)

        report.heading("Objectifs d'épargne")
        goal_rows = [
            [goal["name"], self._money(goal["saved_minor"]),
             self._money(goal["target_minor"]),
             format_percent(goal["progress"], 0),
             date_label(goal["deadline"]) if goal.get("deadline") else "Sans limite"]
            for goal in savings["goals"]
        ]
        if goal_rows:
            report.table(
                ["Objectif", "Épargné", "Cible", "Progression", "Échéance"],
                goal_rows, widths=[140, 90, 90, 70, 90],
                align_right=[False, True, True, True, False],
            )
            report.paragraph(
                f"Épargne totale : {self._money(savings['total_saved_minor'])} sur "
                f"{self._money(savings['total_target_minor'])} "
                f"({format_percent(savings['progress'], 0)}).",
                size=9, color=PDF_NAVY, bold=True,
            )
        else:
            report.paragraph("Aucun objectif d'épargne actif.", color=PDF_MUTED)

        report.heading("Dettes et créances")
        report.key_values([
            ("Dettes restantes (à rembourser)",
             self._money(payable["remaining_minor"]), PDF_RED),
            ("Créances restantes (à encaisser)",
             self._money(receivable["remaining_minor"]), PDF_EMERALD),
        ])

        report.heading("Transactions du mois")
        report.table(
            ["Date", "Type", "Catégorie", "Description", "Montant"],
            [[date_label(t["date"], short=True),
              "Revenu" if t["type"] == "income" else "Dépense",
              t["category_name"], t["description"] or "-",
              ("+" if t["type"] == "income" else "-") + self._money(t["amount_minor"])]
             for t in transactions],
            widths=[72, 46, 100, 180, 90],
            align_right=[False, False, False, False, True],
        )

        report.save(path)
        return path

    # ------------------------------------------------------------------
    # PDF annuel
    # ------------------------------------------------------------------
    def export_year_pdf(self, year, path=None):
        year = int(year)
        start, end = f"{year:04d}-01-01", f"{year:04d}-12-31"
        if path is None:
            path = self._path(f"mybudget_rapport_annuel_{year:04d}.pdf")
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        totals = self.db.totals_by_type(start, end)
        savings = self.db.sum_savings(start, end)
        income, expense = totals["income"], totals["expense"]
        savings_rate = percent(savings, income) if income > 0 else 0.0
        all_to_end = self.db.totals_by_type(end=end)
        balance_end = (all_to_end["income"] - all_to_end["expense"]
                       - self.db.sum_savings(end=end))
        series = self.finance.monthly_series(12, year, 12)
        evolution = self.finance.balance_evolution(12, year, 12)
        evolution_map = {e["month"]: e["value_minor"] for e in evolution}
        expenses = self.finance.category_breakdown("expense", start, end)
        incomes = self.finance.category_breakdown("income", start, end)
        goals = self.finance.savings_overview()
        payable = self.db.debt_totals("payable")
        receivable = self.db.debt_totals("receivable")
        currency = self._currency()

        report = ReportBuilder(
            "Rapport annuel", f"Année {year}",
            footer=f"Rapport annuel {year} - Devise {currency}",
        )
        report.heading("Synthèse annuelle")
        report.key_values([
            ("Revenus de l'année", self._money(income), PDF_EMERALD),
            ("Dépenses de l'année", self._money(expense), PDF_RED),
            ("Épargne nette de l'année", self._money(savings)),
            ("Taux d'épargne annuel", format_percent(savings_rate, 1)),
            ("Solde total au 31 décembre", self._money(balance_end)),
            ("Dépense moyenne par mois", self._money(expense // 12)),
        ])

        report.heading("Évolution mensuelle")
        report.table(
            ["Mois", "Revenus", "Dépenses", "Épargne", "Solde fin de mois"],
            [[month_label(m["year"], m["month"], short=True),
              self._money(m["income_minor"]), self._money(m["expense_minor"]),
              self._money(m["savings_minor"]),
              self._money(evolution_map.get(m["month"], 0))]
             for m in series],
            widths=[80, 105, 105, 105, 120],
            align_right=[False, True, True, True, True],
        )

        report.heading("Dépenses par catégorie")
        report.table(
            ["Catégorie", "Montant", "Part"],
            [[row["name"], self._money(row["total_minor"]),
              format_percent(row["percent"], 1)] for row in expenses],
            widths=[280, 140, 70], align_right=[False, True, True],
        )

        report.heading("Revenus par catégorie")
        report.table(
            ["Catégorie", "Montant", "Part"],
            [[row["name"], self._money(row["total_minor"]),
              format_percent(row["percent"], 1)] for row in incomes],
            widths=[280, 140, 70], align_right=[False, True, True],
        )

        report.heading("Objectifs d'épargne")
        report.table(
            ["Objectif", "Épargné", "Cible", "Progression", "Échéance"],
            [[goal["name"], self._money(goal["saved_minor"]),
              self._money(goal["target_minor"]),
              format_percent(goal["progress"], 0),
              date_label(goal["deadline"]) if goal.get("deadline") else "Sans limite"]
             for goal in goals["goals"]],
            widths=[140, 90, 90, 70, 90],
            align_right=[False, True, True, True, False],
        )

        report.heading("Dettes et créances")
        report.key_values([
            ("Dettes restantes (à rembourser)",
             self._money(payable["remaining_minor"]), PDF_RED),
            ("Créances restantes (à encaisser)",
             self._money(receivable["remaining_minor"]), PDF_EMERALD),
        ])

        report.save(path)
        return path

    # ------------------------------------------------------------------
    # Noms de fichiers
    # ------------------------------------------------------------------
    def default_month_report_path(self, year, month):
        return self._path(f"mybudget_rapport_{int(year):04d}-{int(month):02d}.pdf")

    def backup_file_name(self, extension="json"):
        return f"mybudget_export_{datetime.now():%Y%m%d_%H%M%S}.{extension}"
