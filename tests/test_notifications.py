from datetime import datetime

import pytest

from services.notification_service import NotificationService
from tests.conftest import cat_id


@pytest.fixture
def notifier(db, finance, settings):
    service = NotificationService(db, finance, settings)
    sent = []

    def fake_send(title, message):
        sent.append((title, message))
        return True

    service._send = fake_send
    service.sent = sent
    return service


def test_budget_alerts_thresholds_and_dedupe(db, finance, notifier):
    food = cat_id(db, "Alimentation", "expense")
    db.upsert_budget(2026, 2, food, 100_000)
    db.add_transaction("expense", 75_000, "2026-02-05", food, "Courses")
    alerts = notifier.check_budget_alerts("2026-02-15")
    assert len(alerts) == 1
    assert alerts[0]["title"] == "Alerte budget"
    assert "75 %" in alerts[0]["message"]
    assert notifier.check_budget_alerts("2026-02-15") == []

    db.add_transaction("expense", 20_000, "2026-02-06", food, "Courses 2")
    alerts = notifier.check_budget_alerts("2026-02-16")
    assert len(alerts) == 1 and "95 %" in alerts[0]["message"]
    assert alerts[0]["title"] == "Budget presque épuisé"

    db.add_transaction("expense", 10_000, "2026-02-07", food, "Courses 3")
    alerts = notifier.check_budget_alerts("2026-02-17")
    assert len(alerts) == 1
    assert alerts[0]["title"] == "Budget dépassé"
    assert len(notifier.sent) == 3
    assert notifier.check_budget_alerts("2026-02-17") == []


def test_budget_alerts_do_not_cross_months(db, notifier):
    food = cat_id(db, "Alimentation", "expense")
    db.upsert_budget(2026, 2, food, 100_000)
    db.add_transaction("expense", 75_000, "2026-02-05", food, "Courses")
    assert len(notifier.check_budget_alerts("2026-02-15")) == 1
    # En mars, le budget de février n'existe pas
    assert notifier.check_budget_alerts("2026-03-15") == []


def test_notifications_can_be_disabled(db, finance, notifier, settings):
    food = cat_id(db, "Alimentation", "expense")
    db.upsert_budget(2026, 2, food, 100_000)
    db.add_transaction("expense", 75_000, "2026-02-05", food, "Courses")
    settings.notif_budget = False
    assert notifier.check_budget_alerts("2026-02-15") == []
    settings.notif_budget = True
    settings.notifications_enabled = False
    assert notifier.check_all("2026-02-15", datetime(2026, 2, 15, 19)) == []
    settings.notifications_enabled = True
    assert len(notifier.check_budget_alerts("2026-02-15")) == 1


def test_failed_send_is_retried(db, finance, notifier):
    food = cat_id(db, "Alimentation", "expense")
    db.upsert_budget(2026, 2, food, 100_000)
    db.add_transaction("expense", 75_000, "2026-02-05", food, "Courses")
    notifier._send = lambda title, message: False
    assert notifier.check_budget_alerts("2026-02-15") == []
    notifier._send = lambda title, message: True
    assert len(notifier.check_budget_alerts("2026-02-15")) == 1


def test_savings_goal_notification(db, notifier):
    goal_id = db.add_savings_goal("Ordinateur", 100_000, "2026-12-31")
    db.add_savings_txn(goal_id, 60_000, "2026-02-01")
    assert notifier.check_savings_reached("2026-02-15") == []
    db.add_savings_txn(goal_id, 40_000, "2026-02-16")
    alerts = notifier.check_savings_reached("2026-02-16")
    assert len(alerts) == 1
    assert "Ordinateur" in alerts[0]["message"]
    assert notifier.check_savings_reached("2026-02-16") == []


def test_debt_reminder(db, notifier):
    debt_id = db.add_debt("payable", "Banque", 200_000, "2026-02-18")
    # trop tôt
    assert notifier.check_debt_reminders("2026-02-14") == []
    # J-3
    alerts = notifier.check_debt_reminders("2026-02-15")
    assert len(alerts) == 1
    assert alerts[0]["title"] == "Échéance proche"
    assert notifier.check_debt_reminders("2026-02-15") == []
    assert notifier.check_debt_reminders("2026-02-16") == []
    # Payée -> plus de rappel pour une nouvelle dette
    db.add_debt_payment(debt_id, 200_000, "2026-02-16")
    other = db.add_debt("receivable", "Client", 300_000, "2026-02-20")
    assert notifier.check_debt_reminders("2026-02-18")[0]["title"] == "Échéance proche"
    assert notifier.check_debt_reminders("2026-02-21") == []


def test_overdue_debt_reminder(db, notifier):
    db.add_debt("payable", "Banque", 200_000, "2026-02-10")
    alerts = notifier.check_debt_reminders("2026-02-15")
    assert len(alerts) == 1
    assert alerts[0]["title"] == "Échéance dépassée"
    assert "retard" in alerts[0]["message"]


def test_daily_reminder(db, notifier):
    assert notifier.check_daily_reminder("2026-02-15", datetime(2026, 2, 15, 10)) == []
    assert notifier.check_daily_reminder(now=datetime(2026, 2, 15, 10)) == []
    alerts = notifier.check_daily_reminder("2026-02-15", datetime(2026, 2, 15, 19))
    assert len(alerts) == 1
    assert notifier.check_daily_reminder("2026-02-15", datetime(2026, 2, 15, 20)) == []
    # une transaction existe pour le jour -> pas de rappel
    food = cat_id(db, "Alimentation", "expense")
    db.add_transaction("expense", 1000, "2026-02-16", food, "Café")
    assert notifier.check_daily_reminder("2026-02-16", datetime(2026, 2, 16, 19)) == []
    assert notifier.check_daily_reminder("2026-02-17", datetime(2026, 2, 17, 19))


def test_check_all_dedupes(db, finance, notifier):
    food = cat_id(db, "Alimentation", "expense")
    db.upsert_budget(2026, 2, food, 100_000)
    db.add_transaction("expense", 75_000, "2026-02-05", food, "Courses")
    db.add_debt("payable", "Banque", 200_000, "2026-02-16")
    goal_id = db.add_savings_goal("Voyage", 50_000, "2026-12-31")
    db.add_savings_txn(goal_id, 50_000, "2026-02-01")
    first = notifier.check_all("2026-02-15", datetime(2026, 2, 15, 19))
    assert len(first) == 4  # budget + épargne + dette + rappel
    assert notifier.check_all("2026-02-15", datetime(2026, 2, 15, 19)) == []
    # budget_only n'envoie que les alertes budget
    assert notifier.check_all("2026-02-15", datetime(2026, 2, 15, 19), budget_only=True) == []
