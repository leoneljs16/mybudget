"""Logique financière de MyBudget : calculs exacts à partir de la base."""

from collections import defaultdict
from datetime import date

from utils.dates import (
    MONTHS_SHORT_FR,
    add_days,
    advance_recurring,
    days_in_month,
    last_n_months,
    month_bounds,
    month_label,
    parse_date,
    period_bounds,
    previous_month,
    working_days_elapsed,
)
from utils.money import percent, variation


def _short_month_label(year, month):
    return f"{MONTHS_SHORT_FR[int(month) - 1].capitalize()} {str(int(year))[2:]}"


def _month_key(year, month):
    return f"{int(year):04d}-{int(month):02d}"


def budget_level(pct):
    if pct >= 100:
        return "over"
    if pct >= 90:
        return "danger"
    if pct >= 70:
        return "warning"
    return "ok"


class FinanceService:
    def __init__(self, db):
        self.db = db

    # ------------------------------------------------------------------
    # Soldes et synthèse mensuelle
    # ------------------------------------------------------------------
    def total_available(self):
        totals = self.db.totals_by_type()
        savings = self.db.sum_savings()
        return totals["income"] - totals["expense"] - savings

    def month_summary(self, year, month, today_value=None):
        start, end = month_bounds(year, month)
        totals = self.db.totals_by_type(start, end)
        savings = self.db.sum_savings(start, end)
        income, expense = totals["income"], totals["expense"]
        savings_rate = percent(savings, income) if income > 0 else 0.0
        days_label = working_days_elapsed(year, month, today_value)
        daily_average = expense // max(days_label, 1) if expense else 0
        return {
            "year": int(year),
            "month": int(month),
            "label": month_label(year, month),
            "start": start,
            "end": end,
            "income_minor": income,
            "expense_minor": expense,
            "savings_minor": savings,
            "savings_rate": savings_rate,
            "month_balance_minor": income - expense - savings,
            "daily_average_minor": daily_average,
            "days_elapsed": days_label,
            "transaction_count": self.db.count_transactions(start=start, end=end),
        }

    def dashboard(self, today_value=None):
        ref = parse_date(today_value) if today_value else date.today()
        year, month = ref.year, ref.month
        current = self.month_summary(year, month, ref)
        py, pm = previous_month(year, month)
        previous = self.month_summary(py, pm, ref)
        budget = self.budget_summary(year, month)
        return {
            "year": year,
            "month": month,
            "label": current["label"],
            "income_minor": current["income_minor"],
            "expense_minor": current["expense_minor"],
            "savings_minor": current["savings_minor"],
            "savings_rate": current["savings_rate"],
            "month_balance_minor": current["month_balance_minor"],
            "balance_minor": self.total_available(),
            "daily_average_minor": current["daily_average_minor"],
            "transaction_count": current["transaction_count"],
            "prev_income_minor": previous["income_minor"],
            "prev_expense_minor": previous["expense_minor"],
            "prev_savings_minor": previous["savings_minor"],
            "income_change": variation(current["income_minor"], previous["income_minor"]),
            "expense_change": variation(current["expense_minor"], previous["expense_minor"]),
            "budget": budget,
            "series": self.monthly_series(6, year, month),
            "evolution": self.balance_evolution(6, year, month),
            "recent": self.db.list_transactions(limit=5),
            "savings": self.savings_overview(ref),
            "debts": {
                "payable": self.db.debt_totals("payable"),
                "receivable": self.db.debt_totals("receivable"),
            },
        }

    def monthly_series(self, months=6, end_year=None, end_month=None):
        ref = date.today()
        year = int(end_year) if end_year else ref.year
        month = int(end_month) if end_month else ref.month
        months_list = last_n_months(year, month, months)
        start = month_bounds(*months_list[0])[0]
        end = month_bounds(*months_list[-1])[1]
        totals_map = self.db.monthly_totals_map(start, end)
        result = []
        for y, m in months_list:
            bucket = totals_map.get(_month_key(y, m), {})
            income = int(bucket.get("income", 0))
            expense = int(bucket.get("expense", 0))
            savings = int(bucket.get("savings", 0))
            result.append({
                "year": y,
                "month": m,
                "label": month_label(y, m),
                "short_label": _short_month_label(y, m),
                "income_minor": income,
                "expense_minor": expense,
                "savings_minor": savings,
                "savings_rate": percent(savings, income) if income > 0 else 0.0,
            })
        return result

    def balance_evolution(self, months=6, end_year=None, end_month=None):
        ref = date.today()
        year = int(end_year) if end_year else ref.year
        month = int(end_month) if end_month else ref.month
        months_list = last_n_months(year, month, months)
        start = month_bounds(*months_list[0])[0]
        end = month_bounds(*months_list[-1])[1]
        before = add_days(start, -1).isoformat()
        prior = self.db.totals_by_type(end=before)
        running = prior["income"] - prior["expense"] - self.db.sum_savings(end=before)
        totals_map = self.db.monthly_totals_map(start, end)
        result = []
        for y, m in months_list:
            bucket = totals_map.get(_month_key(y, m), {})
            running += (int(bucket.get("income", 0)) - int(bucket.get("expense", 0))
                        - int(bucket.get("savings", 0)))
            result.append({
                "year": y,
                "month": m,
                "label": month_label(y, m),
                "short_label": _short_month_label(y, m),
                "value_minor": running,
            })
        return result

    # ------------------------------------------------------------------
    # Répartition par catégorie
    # ------------------------------------------------------------------
    def category_breakdown(self, txn_type, start=None, end=None):
        rows = self.db.category_totals(txn_type, start, end)
        total = sum(int(r["total_minor"]) for r in rows)
        for row in rows:
            row["percent"] = percent(row["total_minor"], total)
        return rows

    def top_categories(self, txn_type, start=None, end=None, limit=5):
        return self.category_breakdown(txn_type, start, end)[:limit]

    # ------------------------------------------------------------------
    # Budgets
    # ------------------------------------------------------------------
    def budget_summary(self, year, month):
        items = self.db.budget_status(year, month)
        for item in items:
            item["level"] = budget_level(item["percent"])
        totals = self.db.budget_totals(year, month)
        totals["level"] = budget_level(totals["percent"])
        return {"year": int(year), "month": int(month), "items": items, "totals": totals}

    # ------------------------------------------------------------------
    # Épargne
    # ------------------------------------------------------------------
    def goal_state(self, goal, today_value=None):
        ref = parse_date(today_value) if today_value else date.today()
        if int(goal["saved_minor"]) >= int(goal["target_minor"]):
            return "reached"
        if goal.get("deadline"):
            deadline = parse_date(goal["deadline"])
            if deadline < ref:
                return "late"
            if (deadline - ref).days <= 30:
                return "soon"
        return "active"

    def savings_overview(self, today_value=None):
        goals = self.db.list_goals(include_archived=False)
        for goal in goals:
            goal["state"] = self.goal_state(goal, today_value)
        total_target = sum(int(g["target_minor"]) for g in goals)
        total_saved = sum(int(g["saved_minor"]) for g in goals)
        reached = sum(1 for g in goals if g["state"] == "reached")
        return {
            "goals": goals,
            "count": len(goals),
            "reached": reached,
            "total_target_minor": total_target,
            "total_saved_minor": total_saved,
            "remaining_minor": sum(max(int(g["target_minor"]) - int(g["saved_minor"]), 0)
                                   for g in goals),
            "progress": percent(total_saved, total_target),
        }

    def goal_detail(self, goal_id, today_value=None):
        goal = self.db.get_goal(goal_id)
        if not goal:
            return None
        goal["state"] = self.goal_state(goal, today_value)
        goal["transactions"] = self.db.list_savings_txns(goal_id=goal_id)
        return goal

    def add_savings_deposit(self, goal_id, amount_minor, date_value, note=""):
        amount = abs(int(amount_minor))
        if amount <= 0:
            raise ValueError("Le montant doit être supérieur à zéro.")
        return self.db.add_savings_txn(goal_id, amount, date_value, note)

    def withdraw_savings(self, goal_id, amount_minor, date_value, note=""):
        amount = abs(int(amount_minor))
        if amount <= 0:
            raise ValueError("Le montant doit être supérieur à zéro.")
        return self.db.add_savings_txn(goal_id, -amount, date_value, note)

    # ------------------------------------------------------------------
    # Dettes et créances
    # ------------------------------------------------------------------
    def debt_state(self, debt, today_value=None):
        ref = parse_date(today_value) if today_value else date.today()
        if debt["status"] == "settled" or int(debt["remaining_minor"]) <= 0:
            return "settled"
        due = parse_date(debt["due_date"])
        days = (due - ref).days
        if days < 0:
            return "overdue"
        if days <= 7:
            return "soon"
        return "open"

    def debts_overview(self, direction=None, today_value=None):
        debts = self.db.list_debts(direction=direction)
        for debt in debts:
            debt["state"] = self.debt_state(debt, today_value)
        open_debts = [d for d in debts if d["state"] != "settled"]
        return {
            "items": debts,
            "open_count": len(open_debts),
            "settled_count": len(debts) - len(open_debts),
            "overdue_count": sum(1 for d in debts if d["state"] == "overdue"),
            "totals": self.db.debt_totals(direction),
        }

    def debt_detail(self, debt_id, today_value=None):
        debt = self.db.get_debt(debt_id)
        if not debt:
            return None
        debt["state"] = self.debt_state(debt, today_value)
        return {"debt": debt, "payments": self.db.list_debt_payments(debt_id)}

    # ------------------------------------------------------------------
    # Analyse par période
    # ------------------------------------------------------------------
    PERIOD_LABELS = {
        "this_month": "Ce mois-ci",
        "last_month": "Mois dernier",
        "3_months": "3 derniers mois",
        "this_year": "Cette année",
        "all": "Tout l'historique",
    }

    def _period_days(self, period, start, end, ref):
        if period == "all":
            first = self.db.first_transaction_date()
            if not first:
                return 1
            days = (ref - parse_date(first)).days + 1
            return max(days, 1)
        if period == "this_month":
            return max(working_days_elapsed(ref.year, ref.month, ref), 1)
        if period == "last_month":
            return days_in_month(int(start[:4]), int(start[5:7]))
        if period == "this_year":
            year_start = date(ref.year, 1, 1)
            if int(start[:4]) == ref.year:
                return (ref - year_start).days + 1
            return (parse_date(end) - parse_date(start)).days + 1
        return (parse_date(end) - parse_date(start)).days + 1

    def period_analysis(self, period="this_month", today_value=None):
        ref = parse_date(today_value) if today_value else date.today()
        start, end, prev_start, prev_end = period_bounds(period, ref)
        if period == "all":
            totals = self.db.totals_by_type()
            savings = self.db.sum_savings()
            prev = None
            prev_savings = 0
        else:
            totals = self.db.totals_by_type(start, end)
            savings = self.db.sum_savings(start, end)
            prev = self.db.totals_by_type(prev_start, prev_end)
            prev_savings = self.db.sum_savings(prev_start, prev_end)
        income, expense = totals["income"], totals["expense"]
        savings_rate = percent(savings, income) if income > 0 else 0.0
        if prev is not None:
            income_change = variation(income, prev["income"])
            expense_change = variation(expense, prev["expense"])
            savings_change = variation(savings, prev_savings)
            prev_rate = percent(prev_savings, prev["income"]) if prev["income"] > 0 else 0.0
            prev_income, prev_expense = prev["income"], prev["expense"]
        else:
            income_change = expense_change = savings_change = None
            prev_rate = None
            prev_income = prev_expense = 0
        days = self._period_days(period, start, end, ref)
        expense_categories = self.category_breakdown("expense", start, end)
        income_categories = self.category_breakdown("income", start, end)
        series_window = 12 if period in ("this_year", "all") else 6
        series = self.monthly_series(series_window, ref.year, ref.month)
        evolution = self.balance_evolution(series_window, ref.year, ref.month)
        return {
            "period": period,
            "label": self.PERIOD_LABELS.get(period, period),
            "start": start,
            "end": end,
            "income_minor": income,
            "expense_minor": expense,
            "savings_minor": savings,
            "balance_minor": income - expense - savings,
            "savings_rate": savings_rate,
            "previous_savings_rate": prev_rate,
            "savings_rate_change": (
                savings_rate - prev_rate if prev_rate is not None else None
            ),
            "income_change": income_change,
            "expense_change": expense_change,
            "savings_change": savings_change,
            "prev_income_minor": prev_income,
            "prev_expense_minor": prev_expense,
            "days": days,
            "daily_average_minor": (expense // days) if days else 0,
            "expense_categories": expense_categories,
            "income_categories": income_categories,
            "top_expenses": expense_categories[:5],
            "series": series,
            "evolution": evolution,
            "transaction_count": self.db.count_transactions(start=start, end=end),
        }

    # ------------------------------------------------------------------
    # Calendrier financier
    # ------------------------------------------------------------------
    def calendar_events(self, year, month):
        start, end = month_bounds(year, month)
        events = defaultdict(list)

        for txn in self.db.list_transactions(start=start, end=end):
            is_income = txn["type"] == "income"
            events[txn["date"]].append({
                "kind": txn["type"],
                "title": txn["description"] or txn["category_name"],
                "subtitle": f"{txn['category_name']} • {txn['payment_method']}",
                "amount_minor": int(txn["amount_minor"]),
                "signed_minor": int(txn["amount_minor"]) if is_income else -int(txn["amount_minor"]),
                "icon": txn["category_icon"],
                "color": "#10B981" if is_income else "#EF4444",
                "projected": False,
            })

        for stxn in self.db.list_savings_txns(start=start, end=end):
            positive = int(stxn["amount_minor"]) > 0
            events[stxn["date"]].append({
                "kind": "savings",
                "title": stxn["goal_name"],
                "subtitle": "Dépôt d'épargne" if positive else "Retrait d'épargne",
                "amount_minor": abs(int(stxn["amount_minor"])),
                "signed_minor": int(stxn["amount_minor"]),
                "icon": "piggy-bank",
                "color": "#10B981" if positive else "#F5A524",
                "projected": False,
            })

        for debt in self.db.list_debts(include_settled=False):
            if start <= debt["due_date"] <= end:
                events[debt["due_date"]].append({
                    "kind": "debt_due",
                    "title": f"Échéance : {debt['counterparty']}",
                    "subtitle": ("Dette à rembourser" if debt["direction"] == "payable"
                                 else "Créance à encaisser"),
                    "amount_minor": int(debt["remaining_minor"]),
                    "signed_minor": 0,
                    "icon": "alert-circle",
                    "color": "#F5A524" if debt["direction"] == "payable" else "#3B82F6",
                    "projected": False,
                })

        for payment in self.db.list_debt_payments_between(start, end):
            events[payment["date"]].append({
                "kind": "debt_payment",
                "title": f"Remboursement : {payment['counterparty']}",
                "subtitle": ("Dette remboursée" if payment["direction"] == "payable"
                             else "Créance encaissée"),
                "amount_minor": int(payment["amount_minor"]),
                "signed_minor": 0,
                "icon": "cash",
                "color": "#0EA5E9",
                "projected": False,
            })

        for rec in self.db.list_recurring(active_only=True):
            current = parse_date(rec["next_date"])
            limit = parse_date(rec["end_date"]) if rec["end_date"] else None
            month_end = parse_date(end)
            month_start = parse_date(start)
            guard = 0
            while current <= month_end and guard < 400:
                if limit and current > limit:
                    break
                if current >= month_start:
                    key = current.isoformat()
                    events[key].append({
                        "kind": "recurring",
                        "title": f"Prévu : {rec['description'] or rec['category_name']}",
                        "subtitle": "Transaction récurrente",
                        "amount_minor": int(rec["amount_minor"]),
                        "signed_minor": (int(rec["amount_minor"])
                                         if rec["type"] == "income"
                                         else -int(rec["amount_minor"])),
                        "icon": "repeat",
                        "color": "#3B82F6",
                        "projected": True,
                    })
                current = advance_recurring(
                    current, rec["frequency"], anchor=rec["start_date"]
                )
                guard += 1

        order = {"income": 0, "expense": 1, "savings": 2, "debt_due": 3,
                 "debt_payment": 4, "recurring": 5}
        result = {}
        for day, items in events.items():
            result[day] = sorted(items, key=lambda e: order.get(e["kind"], 9))
        return result


__all__ = ["FinanceService", "budget_level"]
