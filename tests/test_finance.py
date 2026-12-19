import pytest

from services.finance_service import FinanceService, budget_level
from tests.conftest import cat_id


def seed_two_months(db):
    salary = cat_id(db, "Salaire", "income")
    food = cat_id(db, "Alimentation", "expense")
    transport = cat_id(db, "Transport", "expense")
    # Janvier 2026
    db.add_transaction("income", 500_000, "2026-01-05", salary, "Salaire janvier")
    db.add_transaction("expense", 100_000, "2026-01-10", food, "Courses janvier")
    # Février 2026
    db.add_transaction("income", 1_000_000, "2026-02-05", salary, "Salaire février")
    db.add_transaction("expense", 200_000, "2026-02-10", food, "Courses février")
    goal = db.add_savings_goal("Fonds d'urgence", 1_000_000, "2026-12-31")
    db.add_savings_txn(goal, 300_000, "2026-02-12", "Épargne février")
    return {"salary": salary, "food": food, "transport": transport, "goal": goal}


def test_total_available_and_month_summary(db, finance):
    seed_two_months(db)
    assert finance.total_available() == 1_500_000 - 300_000 - 300_000
    summary = finance.month_summary(2026, 2, today_value="2026-02-15")
    assert summary["income_minor"] == 1_000_000
    assert summary["expense_minor"] == 200_000
    assert summary["savings_minor"] == 300_000
    assert summary["savings_rate"] == pytest.approx(30.0)
    assert summary["month_balance_minor"] == 500_000
    assert summary["daily_average_minor"] == 200_000 // 15


def test_savings_withdrawal_reduces_net_savings(db, finance):
    seed_two_months(db)
    goal = db.list_goals()[0]["id"]
    before = finance.total_available()
    finance.withdraw_savings(goal, 100_000, "2026-02-20", "Retrait")
    assert finance.total_available() == before + 100_000
    summary = finance.month_summary(2026, 2, today_value="2026-02-25")
    assert summary["savings_minor"] == 200_000
    with pytest.raises(ValueError):
        finance.withdraw_savings(goal, 999_999_999, "2026-02-21")


def test_dashboard(db, finance):
    seed_two_months(db)
    data = finance.dashboard(today_value="2026-02-15")
    assert data["income_minor"] == 1_000_000
    assert data["expense_minor"] == 200_000
    assert data["savings_rate"] == pytest.approx(30.0)
    assert data["balance_minor"] == 900_000
    assert data["income_change"] == pytest.approx(100.0)
    assert data["expense_change"] == pytest.approx(100.0)
    assert data["prev_income_minor"] == 500_000
    assert len(data["series"]) == 6
    assert data["series"][-1]["year"] == 2026 and data["series"][-1]["month"] == 2
    assert data["series"][-1]["income_minor"] == 1_000_000
    assert data["series"][-2]["month"] == 1
    assert data["evolution"][-1]["value_minor"] == 900_000
    assert len(data["recent"]) == 4  # l'épargne n'est pas une transaction


def test_budget_progress_and_levels(db, finance):
    ctx = seed_two_months(db)
    budget_id = db.upsert_budget(2026, 2, ctx["food"], 250_000)
    summary = finance.budget_summary(2026, 2)
    item = summary["items"][0]
    assert item["id"] == budget_id
    assert item["spent_minor"] == 200_000
    assert item["remaining_minor"] == 50_000
    assert item["percent"] == pytest.approx(80.0)
    assert item["level"] == "warning"
    assert summary["totals"]["limit_minor"] == 250_000
    assert summary["totals"]["spent_minor"] == 200_000

    db.add_transaction("expense", 60_000, "2026-02-14", ctx["food"], "Restaurant")
    updated = finance.budget_summary(2026, 2)["items"][0]
    assert updated["spent_minor"] == 260_000
    assert updated["remaining_minor"] == -10_000
    assert updated["percent"] == pytest.approx(104.0)
    assert updated["level"] == "over"

    # Une dépense hors catégorie budgétée ne consomme pas le budget.
    db.add_transaction("expense", 500_000, "2026-02-14", ctx["transport"], "Taxi")
    assert finance.budget_summary(2026, 2)["items"][0]["spent_minor"] == 260_000

    assert budget_level(69.9) == "ok"
    assert budget_level(70) == "warning"
    assert budget_level(90) == "danger"
    assert budget_level(100) == "over"


def test_category_breakdown_and_top(db, finance):
    ctx = seed_two_months(db)
    db.add_transaction("expense", 50_000, "2026-02-11", ctx["transport"], "Bus")
    breakdown = finance.category_breakdown("expense", "2026-02-01", "2026-02-28")
    assert [r["name"] for r in breakdown] == ["Alimentation", "Transport"]
    assert breakdown[0]["total_minor"] == 200_000
    assert breakdown[0]["percent"] == pytest.approx(80.0)
    assert sum(r["percent"] for r in breakdown) == pytest.approx(100.0)
    assert len(finance.top_categories("expense", "2026-02-01", "2026-02-28", 1)) == 1


def test_savings_goal_states_and_overview(db, finance):
    ctx = seed_two_months(db)
    goal_id = ctx["goal"]
    overview = finance.savings_overview("2026-06-01")
    goal = overview["goals"][0]
    assert goal["saved_minor"] == 300_000
    assert goal["progress"] == pytest.approx(30.0)
    assert goal["state"] == "active"
    assert overview["total_saved_minor"] == 300_000
    assert overview["remaining_minor"] == 700_000

    finance.add_savings_deposit(goal_id, 700_000, "2026-06-02", "Complément")
    detail = finance.goal_detail(goal_id, "2026-06-03")
    assert detail["state"] == "reached"
    assert detail["saved_minor"] == 1_000_000
    assert len(detail["transactions"]) == 2
    assert finance.savings_overview("2026-06-03")["reached"] == 1

    # objectif en retard
    late_id = db.add_savings_goal("Voyage", 500_000, "2026-03-01")
    assert finance.goal_detail(late_id, "2026-06-03")["state"] == "late"
    soon_id = db.add_savings_goal("Formation", 100_000, "2026-06-20")
    assert finance.goal_detail(soon_id, "2026-06-03")["state"] == "soon"


def test_debts_lifecycle(db, finance):
    salary = cat_id(db, "Salaire", "income")
    debt_id = db.add_debt("payable", "Banque", 500_000, "2026-03-10", "Prêt")
    detail = finance.debt_detail(debt_id, "2026-02-15")
    assert detail["debt"]["remaining_minor"] == 500_000
    assert detail["debt"]["state"] == "open"

    db.add_debt_payment(debt_id, 200_000, "2026-02-20", "Premier versement")
    detail = finance.debt_detail(debt_id, "2026-02-21")
    assert detail["debt"]["remaining_minor"] == 300_000
    assert detail["debt"]["paid_minor"] == 200_000
    assert detail["debt"]["progress"] == pytest.approx(40.0)
    assert len(detail["payments"]) == 1

    with pytest.raises(ValueError):
        db.add_debt_payment(debt_id, 300_001, "2026-02-22")

    second_payment = db.add_debt_payment(debt_id, 300_000, "2026-02-25")
    detail = finance.debt_detail(debt_id, "2026-02-26")
    assert detail["debt"]["remaining_minor"] == 0
    assert detail["debt"]["status"] == "settled"
    assert detail["debt"]["state"] == "settled"
    assert finance.debts_overview("payable")["open_count"] == 0
    assert finance.debts_overview("payable")["settled_count"] == 1
    assert finance.debts_overview("payable")["totals"]["remaining_minor"] == 0

    with pytest.raises(ValueError):
        db.add_debt_payment(debt_id, 1, "2026-02-26")

    # suppression d'un remboursement -> réouverture
    assert db.delete_debt_payment(second_payment)
    detail = finance.debt_detail(debt_id, "2026-02-27")
    assert detail["debt"]["status"] == "open"
    assert detail["debt"]["remaining_minor"] == 300_000

    # marquer comme réglée manuellement
    assert db.set_debt_status(debt_id, "settled")
    assert finance.debt_detail(debt_id)["debt"]["state"] == "settled"
    db.set_debt_status(debt_id, "open")

    # retard / proche échéance
    assert finance.debt_state(db.get_debt(debt_id), "2026-03-11") == "overdue"
    assert finance.debt_state(db.get_debt(debt_id), "2026-03-05") == "soon"

    receivable = db.add_debt("receivable", "Ami", 100_000, "2026-04-01")
    db.add_debt_payment(receivable, 50_000, "2026-03-01")
    overview = finance.debts_overview("receivable", "2026-03-02")
    assert overview["totals"]["remaining_minor"] == 50_000
    assert overview["items"][0]["counterparty"] == "Ami"

    # Les dettes n'affectent pas le solde des transactions
    assert finance.total_available() == 0
    db.add_transaction("income", 100_000, "2026-01-01", salary)


def test_goal_target_update_and_debt_update(db, finance):
    debt_id = db.add_debt("payable", "Ami", 100_000, "2026-05-01")
    db.add_debt_payment(debt_id, 80_000, "2026-02-01")
    with pytest.raises(ValueError):
        db.update_debt(debt_id, principal_minor=50_000)
    assert db.update_debt(debt_id, principal_minor=200_000)
    assert db.get_debt(debt_id)["remaining_minor"] == 120_000
    goal_id = db.add_savings_goal("Projet", 100_000, None)
    assert db.update_savings_goal(goal_id, target_minor=200_000, deadline="2026-12-31")
    goal = db.get_goal(goal_id)
    assert goal["target_minor"] == 200_000 and goal["deadline"] == "2026-12-31"


def test_period_analysis(db, finance):
    seed_two_months(db)
    analysis = finance.period_analysis("this_month", today_value="2026-02-15")
    assert analysis["label"] == "Ce mois-ci"
    assert analysis["income_minor"] == 1_000_000
    assert analysis["expense_minor"] == 200_000
    assert analysis["savings_minor"] == 300_000
    assert analysis["savings_rate"] == pytest.approx(30.0)
    assert analysis["previous_savings_rate"] == pytest.approx(0.0)
    assert analysis["savings_rate_change"] == pytest.approx(30.0)
    assert analysis["income_change"] == pytest.approx(100.0)
    assert analysis["expense_change"] == pytest.approx(100.0)
    assert analysis["prev_income_minor"] == 500_000
    assert analysis["daily_average_minor"] == 200_000 // 15
    assert len(analysis["series"]) == 6
    assert analysis["evolution"][-1]["value_minor"] == 900_000
    assert analysis["top_expenses"][0]["name"] == "Alimentation"

    last = finance.period_analysis("last_month", today_value="2026-02-15")
    assert last["income_minor"] == 500_000
    assert last["expense_minor"] == 100_000
    assert last["savings_minor"] == 0

    all_time = finance.period_analysis("all", today_value="2026-02-15")
    assert all_time["income_minor"] == 1_500_000
    assert all_time["expense_minor"] == 300_000
    assert all_time["savings_minor"] == 300_000
    assert all_time["income_change"] is None
    assert len(all_time["series"]) == 12
    assert finance.period_analysis("this_year", today_value="2026-02-15")["income_minor"] == 1_500_000
    assert finance.period_analysis("3_months", today_value="2026-02-15")["income_minor"] == 1_500_000


def test_calendar_events(db, finance):
    ctx = seed_two_months(db)
    db.add_transaction("expense", 40_000, "2026-02-14", ctx["transport"], "Taxi")
    debt_id = db.add_debt("payable", "Banque", 200_000, "2026-02-20")
    db.add_debt_payment(debt_id, 50_000, "2026-02-18")
    db.add_recurring("expense", 30_000, ctx["food"], "Abonnement", "Carte bancaire",
                     "monthly", "2026-02-25", active=1, next_date="2026-02-25")
    events = finance.calendar_events(2026, 2)
    kinds = lambda day: {e["kind"] for e in events.get(day, [])}
    assert "expense" in kinds("2026-02-10")
    assert "income" in kinds("2026-02-05")
    assert "savings" in kinds("2026-02-12")
    assert "debt_due" in kinds("2026-02-20")
    assert "debt_payment" in kinds("2026-02-18")
    assert "recurring" in kinds("2026-02-25")
    rec_event = [e for e in events["2026-02-25"] if e["kind"] == "recurring"][0]
    assert rec_event["projected"] is True
    assert "income" not in kinds("2026-02-01")
