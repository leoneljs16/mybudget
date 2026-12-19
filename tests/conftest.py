import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from database.db_manager import DatabaseManager
from services.finance_service import FinanceService
from services.settings_service import SettingsService


@pytest.fixture
def db(tmp_path):
    manager = DatabaseManager(str(tmp_path / "mybudget_test.db"))
    yield manager
    manager.close()


@pytest.fixture
def finance(db):
    return FinanceService(db)


@pytest.fixture
def settings(db):
    return SettingsService(db)


def cat_id(db, name, category_type):
    for category in db.list_categories(category_type):
        if category["name"] == name:
            return category["id"]
    raise AssertionError("Catégorie introuvable : " + name)
