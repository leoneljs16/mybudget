import pytest

from services.recurring_service import RecurringService
from tests.conftest import cat_id


@pytest.fixture
def recurring(db):
    return RecurringService(db)


def txns(db):
    return sorted(db.list_transactions(), key=lambda t: (t["date"], t["id"]))


def test_daily_recurring_no_duplicates(db, recurring):
    food = cat_id(db, "Alimentation", "expense")
    rec_id = db.add_recurring("expense", 20_000, food, "Pain", "Espèces",
                              "daily", "2026-01-01")
    created = recurring.process_due("2026-01-03")
    assert len(created) == 3
    assert [t["date"] for t in txns(db)] == ["2026-01-01", "2026-01-02", "2026-01-03"]
    assert all(t["recurring_id"] == rec_id for t in txns(db))

    # Un second appel ne crée aucun doublon
    assert recurring.process_due("2026-01-03") == []
    assert db.count_transactions() == 3
    assert db.get_recurring(rec_id)["next_date"] == "2026-01-04"

    # Avance d'un jour
    assert len(recurring.process_due("2026-01-04")) == 1
    assert db.count_transactions() == 4


def test_weekly_and_yearly(db, recurring):
    food = cat_id(db, "Alimentation", "expense")
    db.add_recurring("expense", 20_000, food, "Marché", "Espèces",
                     "weekly", "2026-01-01")
    created = recurring.process_due("2026-01-20")
    assert len(created) == 3  # 1, 8, 15 janvier

    salary = cat_id(db, "Salaire", "income")
    db.add_recurring("income", 500_000, salary, "Prime annuelle", "Virement bancaire",
                     "yearly", "2024-02-29")
    recurring.process_due("2026-03-01")
    yearly = [t for t in db.list_transactions(txn_type="income")]
    assert sorted(t["date"] for t in yearly) == ["2024-02-29", "2025-02-28", "2026-02-28"]


def test_monthly_anchor_end_of_month(db, recurring):
    food = cat_id(db, "Alimentation", "expense")
    rec_id = db.add_recurring("expense", 50_000, food, "Loyer", "Virement bancaire",
                              "monthly", "2026-01-31")
    created = recurring.process_due("2026-04-15")
    assert len(created) == 3
    assert [t["date"] for t in txns(db)] == ["2026-01-31", "2026-02-28", "2026-03-31"]
    rec = db.get_recurring(rec_id)
    assert rec["next_date"] == "2026-04-30"
    assert rec["active"] == 1

    # Vérifie la stabilité du jour d'ancrage sur plusieurs mois
    assert len(recurring.process_due("2026-06-01")) == 2  # 30/04 et 31/05
    dates = [t["date"] for t in txns(db)]
    assert dates[:5] == ["2026-01-31", "2026-02-28", "2026-03-31", "2026-04-30", "2026-05-31"]
    assert db.get_recurring(rec_id)["next_date"] == "2026-06-30"
    assert len(recurring.process_due("2026-06-30")) == 1
    assert txns(db)[-1]["date"] == "2026-06-30"


def test_end_date_deactivates(db, recurring):
    food = cat_id(db, "Alimentation", "expense")
    rec_id = db.add_recurring("expense", 10_000, food, "Abonnement", "Carte bancaire",
                              "monthly", "2026-01-01", end_date="2026-03-15")
    created = recurring.process_due("2026-06-01")
    assert len(created) == 3  # 1er janvier, février, mars
    rec = db.get_recurring(rec_id)
    assert rec["active"] == 0
    assert rec["next_date"] == "2026-04-01"
    assert recurring.process_due("2026-12-31") == []
    assert db.count_transactions() == 3


def test_inactive_recurring_ignored(db, recurring):
    food = cat_id(db, "Alimentation", "expense")
    db.add_recurring("expense", 10_000, food, "Pause", "Espèces",
                     "daily", "2026-01-01", active=0)
    assert recurring.process_due("2026-01-05") == []
    assert db.count_transactions() == 0


def test_crash_recovery_idempotent(db, recurring):
    food = cat_id(db, "Alimentation", "expense")
    rec_id = db.add_recurring("expense", 10_000, food, "Quotidien", "Espèces",
                              "daily", "2026-01-01")
    recurring.process_due("2026-01-02")
    assert db.count_transactions() == 2
    # Simule un crash : la date suivante est réinitialisée au début
    db.set_recurring_next_date(rec_id, "2026-01-01")
    assert recurring.process_due("2026-01-02") == []
    assert db.count_transactions() == 2
    # Et la récurrence continue normalement
    assert len(recurring.process_due("2026-01-03")) == 1
    assert db.count_transactions() == 3


def test_update_frequency_resets_schedule(db, recurring):
    food = cat_id(db, "Alimentation", "expense")
    rec_id = db.add_recurring("expense", 10_000, food, "Journalier", "Espèces",
                              "daily", "2026-01-01")
    recurring.process_due("2026-01-02")
    assert db.count_transactions() == 2
    db.update_recurring(rec_id, frequency="weekly", start_date="2026-01-01")
    assert db.get_recurring(rec_id)["next_date"] == "2026-01-01"
    created = recurring.process_due("2026-01-15")
    # 1er janvier déjà présent (ignoré) ; 8 et 15 janvier créés
    assert len(created) == 2
    assert db.count_transactions() == 4


def test_recurring_validation(db):
    food = cat_id(db, "Alimentation", "expense")
    with pytest.raises(ValueError):
        db.add_recurring("income", 10_000, food, "Mauvais type", "Espèces",
                         "daily", "2026-01-01")
    with pytest.raises(ValueError):
        db.add_recurring("expense", 10_000, food, "Fréquence", "Espèces",
                         "hourly", "2026-01-01")
    with pytest.raises(ValueError):
        db.add_recurring("expense", 0, food, "Montant", "Espèces",
                         "daily", "2026-01-01")
    with pytest.raises(ValueError):
        db.add_recurring("expense", 10_000, food, "Dates", "Espèces",
                         "daily", "2026-02-01", end_date="2026-01-01")
