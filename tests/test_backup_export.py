import json
import os
from datetime import datetime

import pytest

from services.backup_service import BackupService
from services.export_service import ExportService
from tests.conftest import cat_id


def populate(db):
    salary = cat_id(db, "Salaire", "income")
    food = cat_id(db, "Alimentation", "expense")
    transport = cat_id(db, "Transport", "expense")
    goal = db.add_savings_goal("Ordinateur", 2_000_000, "2026-12-31", "MacBook")
    db.add_savings_txn(goal, 500_000, "2026-01-15", "Premier versement")
    db.add_transaction("income", 1_000_000, "2026-01-05", salary, "Salaire janvier",
                       "Virement bancaire")
    db.add_transaction("expense", 200_000, "2026-01-10", food, "Courses ; marché")
    db.add_transaction("expense", 50_000, "2026-01-12", transport, "Bus")
    db.upsert_budget(2026, 1, food, 300_000)
    debt = db.add_debt("payable", "Banque", 500_000, "2026-06-01", "Prêt")
    db.add_debt_payment(debt, 100_000, "2026-01-20")
    db.add_recurring("expense", 30_000, food, "Abonnement", "Carte bancaire",
                     "monthly", "2026-01-01")
    db.set_setting("currency", "MGA")
    db.set_setting("notif_budget", "0")
    return {"goal": goal, "debt": debt}


# ----------------------------------------------------------------------
# Sauvegarde / restauration
# ----------------------------------------------------------------------
def test_backup_restore_roundtrip(db, tmp_path):
    populate(db)
    service = BackupService(db, str(tmp_path / "backups"))
    before = db.export_data()
    backup_path = service.create_backup()
    assert os.path.isfile(backup_path)
    payload = json.load(open(backup_path, encoding="utf-8"))
    assert payload["app"] == "MyBudget"
    assert payload["schema_version"] >= 1
    assert "transactions" in payload["tables"]

    # Modifications après la sauvegarde
    food = cat_id(db, "Alimentation", "expense")
    db.add_transaction("expense", 999, "2026-02-01", food, "Après sauvegarde")
    db.set_setting("currency", "EUR")
    db.delete_savings_goal(db.list_goals()[0]["id"])

    service.restore_backup(backup_path)
    after = db.export_data()
    assert after == before
    assert db.get_setting("currency") == "MGA"
    assert db.get_setting("notif_budget") == "0"
    assert db.count_transactions() == 3
    assert len(db.list_goals()) == 1
    ok, result, _ = db.check_integrity()
    assert ok and result == "ok"


def test_backup_rejects_invalid_files(db, tmp_path):
    service = BackupService(db, str(tmp_path / "backups"))
    populate(db)
    path = service.create_backup()
    original = json.load(open(path, encoding="utf-8"))

    wrong = dict(original)
    wrong["app"] = "AutreApp"
    bad_path = str(tmp_path / "wrong.json")
    json.dump(wrong, open(bad_path, "w", encoding="utf-8"))
    with pytest.raises(ValueError):
        service.restore_backup(bad_path)

    missing = dict(original)
    missing["tables"] = {"transactions": []}
    bad_path2 = str(tmp_path / "missing.json")
    json.dump(missing, open(bad_path2, "w", encoding="utf-8"))
    with pytest.raises(ValueError):
        service.restore_backup(bad_path2)

    future = dict(original)
    future["schema_version"] = 999
    bad_path3 = str(tmp_path / "future.json")
    json.dump(future, open(bad_path3, "w", encoding="utf-8"))
    with pytest.raises(ValueError):
        service.restore_backup(bad_path3)

    corrupt = str(tmp_path / "corrupt.json")
    open(corrupt, "w", encoding="utf-8").write("{not json")
    with pytest.raises(ValueError):
        service.restore_backup(corrupt)

    assert len(service.list_backups()) == 1


def test_restore_is_atomic_on_error(db, tmp_path):
    populate(db)
    service = BackupService(db, str(tmp_path / "backups"))
    path = service.create_backup()
    before = db.export_data()
    payload = json.load(open(path, encoding="utf-8"))
    # Corruption : transaction orpheline (catégorie inexistante)
    payload["tables"]["transactions"].append({
        "id": 9999, "type": "expense", "amount_minor": 100, "date": "2026-01-01",
        "category_id": 999999, "description": "orpheline", "payment_method": "Espèces",
        "note": "", "recurring_id": None, "occurrence_key": None,
        "created_at": "2026-01-01T00:00:00", "updated_at": "2026-01-01T00:00:00",
    })
    bad = str(tmp_path / "bad.json")
    json.dump(payload, open(bad, "w", encoding="utf-8"))
    with pytest.raises(ValueError):
        service.restore_backup(bad)
    assert db.export_data() == before


def test_list_and_delete_backups(db, tmp_path):
    service = BackupService(db, str(tmp_path / "backups"))
    p1 = service.create_backup()
    p2 = service.create_backup(os.path.join(str(tmp_path / "backups"), "mybudget_backup_2.json"))
    backups = service.list_backups()
    assert {b["filename"] for b in backups} == {
        os.path.basename(p1), "mybudget_backup_2.json"
    }
    assert service.delete_backup(p1)
    assert not service.delete_backup(p1)
    with pytest.raises(ValueError):
        service.delete_backup("/etc/passwd")


def test_reset_all_data_keeps_settings(db, tmp_path):
    populate(db)
    db.reset_all_data(keep_settings=True)
    assert db.count_transactions() == 0
    assert db.list_goals() == []
    assert db.list_debts() == []
    assert db.list_recurring() == []
    assert len(db.list_categories()) == 19
    assert db.get_setting("currency") == "MGA"
    assert db.get_setting("notif_budget") == "0"
    assert db.get_setting("masked") == "0"
    ok, _, _ = db.check_integrity()
    assert ok
    # La base reste utilisable
    food = cat_id(db, "Alimentation", "expense")
    assert db.add_transaction("expense", 1000, "2026-01-01", food, "Test")


# ----------------------------------------------------------------------
# Exports
# ----------------------------------------------------------------------
def test_csv_export(db, tmp_path, finance):
    populate(db)
    service = ExportService(db, finance, str(tmp_path / "exports"))
    path = service.export_month_csv(2026, 1)
    assert os.path.isfile(path)
    raw = open(path, "rb").read()
    assert raw.startswith(b"\xef\xbb\xbf")
    text = raw.decode("utf-8-sig")
    lines = text.strip().splitlines()
    assert lines[0].split(";")[:3] == ["Date", "Type", "Catégorie"]
    assert len(lines) == 4  # en-tête + 3 transactions
    assert "Salaire janvier" in text
    assert "Revenu" in text and "Dépense" in text
    # le point-virgule dans la description est échappé par des guillemets CSV
    assert '"Courses ; marché"' in text
    assert "1000" in text and "2000" in text


def test_csv_export_with_other_currency(db, tmp_path, finance):
    populate(db)
    db.set_setting("currency", "EUR")
    service = ExportService(db, finance, str(tmp_path / "exports"))
    path = service.export_month_csv(2026, 1)
    text = open(path, encoding="utf-8-sig").read()
    assert "EUR" in text
    assert "10000,00" in text  # 1 000 000 unités mineures = 10 000,00 EUR


def test_pdf_monthly_report(db, tmp_path, finance):
    populate(db)
    service = ExportService(db, finance, str(tmp_path / "exports"))
    path = service.export_month_pdf(2026, 1)
    assert os.path.isfile(path)
    data = open(path, "rb").read()
    assert data.startswith(b"%PDF-1.4")
    assert data.rstrip().endswith(b"%%EOF")
    assert b"MyBudget" in data
    assert b"Rapport mensuel" in data
    assert len(data) > 1500
    assert path.endswith("mybudget_rapport_2026-01.pdf")


def test_pdf_annual_report(db, tmp_path, finance):
    populate(db)
    service = ExportService(db, finance, str(tmp_path / "exports"))
    path = service.export_year_pdf(2026)
    data = open(path, "rb").read()
    assert data.startswith(b"%PDF-1.4")
    assert data.rstrip().endswith(b"%%EOF")
    assert b"Rapport annuel" in data
    assert len(data) > 1500


def test_pdf_reports_on_empty_database(db, tmp_path, finance):
    service = ExportService(db, finance, str(tmp_path / "exports"))
    month_path = service.export_month_pdf(2026, 1)
    year_path = service.export_year_pdf(2026)
    for path in (month_path, year_path):
        data = open(path, "rb").read()
        assert data.startswith(b"%PDF-1.4") and data.rstrip().endswith(b"%%EOF")
