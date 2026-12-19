import sqlite3

import pytest

from database.db_manager import DatabaseManager
from tests.conftest import cat_id


def test_schema_created_and_integrity(db):
    ok, result, fk = db.check_integrity()
    assert ok and result == "ok" and fk == []
    tables = {r["name"] for r in db.conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
    required = {
        "transactions", "categories", "budgets", "savings_goals",
        "savings_transactions", "debts", "debt_payments",
        "recurring_transactions", "settings",
    }
    assert required.issubset(tables)
    assert db.conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1


def test_default_categories_seeded_once(tmp_path):
    path = str(tmp_path / "twice.db")
    manager = DatabaseManager(path)
    first_count = len(manager.list_categories())
    manager.close()
    again = DatabaseManager(path)
    assert len(again.list_categories()) == first_count
    assert len(again.list_categories("income")) == 7
    assert len(again.list_categories("expense")) == 12
    again.close()


def test_constraints_reject_bad_data(db):
    with pytest.raises(sqlite3.IntegrityError):
        db.conn.execute(
            "INSERT INTO transactions (type, amount_minor, date, category_id, created_at, updated_at) "
            "VALUES ('other', 100, '2026-01-01', 1, 'x', 'x')"
        )
    with pytest.raises(sqlite3.IntegrityError):
        db.conn.execute(
            "INSERT INTO transactions (type, amount_minor, date, category_id, created_at, updated_at) "
            "VALUES ('income', -5, '2026-01-01', 1, 'x', 'x')"
        )
    with pytest.raises(sqlite3.IntegrityError):
        db.conn.execute(
            "INSERT INTO transactions (type, amount_minor, date, category_id, created_at, updated_at) "
            "VALUES ('income', 100, '01/01/2026', 1, 'x', 'x')"
        )


def test_transaction_crud_and_validation(db):
    salary = cat_id(db, "Salaire", "income")
    food = cat_id(db, "Alimentation", "expense")
    txn_id = db.add_transaction("income", 500_000, "2026-01-05", salary,
                                description="Salaire janvier", payment_method="Virement bancaire")
    assert txn_id
    txn = db.get_transaction(txn_id)
    assert txn["amount_minor"] == 500_000
    assert txn["category_name"] == "Salaire"

    with pytest.raises(ValueError):
        db.add_transaction("expense", 1000, "2026-01-05", salary)
    with pytest.raises(ValueError):
        db.add_transaction("income", 0, "2026-01-05", salary)
    with pytest.raises(ValueError):
        db.add_transaction("income", 1000, "date-invalide", salary)

    assert db.update_transaction(txn_id, amount_minor=600_000, category_id=salary,
                                 description="Salaire corrigé")
    assert db.get_transaction(txn_id)["amount_minor"] == 600_000
    assert db.delete_transaction(txn_id)
    assert db.get_transaction(txn_id) is None
    assert not db.delete_transaction(txn_id)

    # catégorie de dépense pour une transaction de revenu refusée
    with pytest.raises(ValueError):
        db.add_transaction("income", 1000, "2026-01-05", food)


def test_category_cannot_be_deleted_when_used(db):
    food = cat_id(db, "Alimentation", "expense")
    db.add_transaction("expense", 10_000, "2026-01-01", food)
    with pytest.raises(ValueError):
        db.delete_category(food)


def test_budget_upsert_unique(db):
    food = cat_id(db, "Alimentation", "expense")
    transport = cat_id(db, "Transport", "expense")
    budget_id = db.upsert_budget(2026, 1, food, 300_000)
    same_id = db.upsert_budget(2026, 1, food, 350_000)
    assert budget_id == same_id
    assert len(db.budget_status(2026, 1)) == 1
    assert db.get_budget(budget_id)["limit_minor"] == 350_000

    salary = cat_id(db, "Salaire", "income")
    with pytest.raises(ValueError):
        db.upsert_budget(2026, 1, salary, 1000)
    with pytest.raises(ValueError):
        db.upsert_budget(2026, 13, transport, 1000)
    with pytest.raises(ValueError):
        db.upsert_budget(2026, 1, transport, 0)


def test_recurring_occurrence_unique(db):
    food = cat_id(db, "Alimentation", "expense")
    rec_id = db.add_recurring("expense", 20_000, food, "Loyer", "Virement bancaire",
                              "monthly", "2026-01-01")
    first = db.add_transaction("expense", 20_000, "2026-01-01", food,
                               recurring_id=rec_id, occurrence_key="1:2026-01-01",
                               ignore_duplicate=True)
    second = db.add_transaction("expense", 20_000, "2026-01-01", food,
                                recurring_id=rec_id, occurrence_key="1:2026-01-01",
                                ignore_duplicate=True)
    assert first is not None and second is None
    assert db.count_transactions() == 1


def test_foreign_keys_and_cascades(db):
    goal_id = db.add_savings_goal("Ordinateur", 1_000_000, "2026-12-31")
    db.add_savings_txn(goal_id, 100_000, "2026-01-01")
    debt_id = db.add_debt("payable", "Banque", 500_000, "2026-06-01")
    db.add_debt_payment(debt_id, 100_000, "2026-01-15")
    assert db.delete_savings_goal(goal_id)
    assert db.list_savings_txns(goal_id=goal_id) == []
    assert db.delete_debt(debt_id)
    assert db.list_debt_payments(debt_id) == []


def test_settings_defaults_and_persistence(db):
    assert db.get_setting("currency") == "MGA"
    db.set_setting("currency", "EUR")
    assert db.get_setting("currency") == "EUR"
    assert db.get_bool("masked", False) is False
    db.set_setting("masked", "1")
    assert db.get_bool("masked") is True
