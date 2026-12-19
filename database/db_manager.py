"""Gestionnaire de base de données SQLite pour MyBudget.

Toutes les opérations d'écriture sont atomiques. Les montants sont des
entiers en unités mineures (1/100 d'unité monétaire) : aucun flottant.
"""

import os
import sqlite3

from config import (
    DEFAULT_EXPENSE_CATEGORIES,
    DEFAULT_INCOME_CATEGORIES,
    DEFAULT_SETTINGS,
    PAYMENT_METHODS,
)
from database import migrations
from utils.dates import month_bounds, now_iso, parse_date, to_iso
from utils.money import percent


class DatabaseManager:
    def __init__(self, db_path, initialize=True):
        self.db_path = db_path
        if db_path != ":memory:":
            parent = os.path.dirname(os.path.abspath(db_path))
            if parent and not os.path.isdir(parent):
                os.makedirs(parent, exist_ok=True)
        self.conn = sqlite3.connect(db_path, timeout=15, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        try:
            self.conn.execute("PRAGMA journal_mode = WAL")
        except sqlite3.DatabaseError:
            pass
        self.conn.execute("PRAGMA synchronous = NORMAL")
        if initialize:
            self.initialize()

    # ------------------------------------------------------------------
    # Initialisation
    # ------------------------------------------------------------------
    def initialize(self):
        migrations.migrate(self.conn)
        with self.conn:
            self._seed_defaults(self.conn)

    def _seed_defaults(self, conn):
        timestamp = now_iso()
        rows = []
        for name, icon, color in DEFAULT_INCOME_CATEGORIES:
            rows.append((name, "income", icon, color, 1, timestamp))
        for name, icon, color in DEFAULT_EXPENSE_CATEGORIES:
            rows.append((name, "expense", icon, color, 1, timestamp))
        conn.executemany(
            """INSERT OR IGNORE INTO categories
               (name, type, icon, color, is_default, created_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            rows,
        )
        for key, value in DEFAULT_SETTINGS.items():
            conn.execute(
                """INSERT OR IGNORE INTO settings (key, value, updated_at)
                   VALUES (?, ?, ?)""",
                (key, str(value), timestamp),
            )

    def close(self):
        try:
            self.conn.close()
        except sqlite3.Error:
            pass

    def check_integrity(self):
        result = self.conn.execute("PRAGMA integrity_check").fetchone()[0]
        fk = self.conn.execute("PRAGMA foreign_key_check").fetchall()
        return result == "ok" and not fk, result, [dict(r) for r in fk]

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _clean_text(value, max_length=500, field="Texte"):
        text = ("" if value is None else str(value)).strip()
        if len(text) > max_length:
            text = text[:max_length]
        return text

    @staticmethod
    def _validate_date(value, field="Date"):
        try:
            return to_iso(parse_date(value))
        except (ValueError, TypeError):
            raise ValueError(f"{field} invalide. Format attendu : AAAA-MM-JJ.")

    def _get_category(self, category_id):
        row = self.conn.execute(
            "SELECT * FROM categories WHERE id = ?", (category_id,)
        ).fetchone()
        return dict(row) if row else None

    def _category_for_type(self, category_id, txn_type):
        category = self._get_category(category_id)
        if not category:
            raise ValueError("Catégorie introuvable.")
        if category["type"] != txn_type:
            raise ValueError("La catégorie ne correspond pas au type de transaction.")
        return category

    # ------------------------------------------------------------------
    # Catégories
    # ------------------------------------------------------------------
    def list_categories(self, category_type=None):
        sql = "SELECT * FROM categories"
        params = []
        if category_type:
            sql += " WHERE type = ?"
            params.append(category_type)
        sql += " ORDER BY id"
        return [dict(r) for r in self.conn.execute(sql, params).fetchall()]

    def get_category(self, category_id):
        return self._get_category(category_id)

    def add_category(self, name, category_type, icon="tag", color="#64748B"):
        name = self._clean_text(name, 60, "Nom")
        if not name:
            raise ValueError("Le nom de la catégorie est obligatoire.")
        if category_type not in ("income", "expense"):
            raise ValueError("Type de catégorie invalide.")
        with self.conn:
            cursor = self.conn.execute(
                """INSERT INTO categories
                   (name, type, icon, color, is_default, created_at)
                   VALUES (?, ?, ?, ?, 0, ?)""",
                (name, category_type, icon, color, now_iso()),
            )
            return cursor.lastrowid

    def delete_category(self, category_id):
        category = self._get_category(category_id)
        if not category:
            return False
        usage = self.conn.execute(
            """SELECT (SELECT COUNT(*) FROM transactions WHERE category_id = ?)
                    + (SELECT COUNT(*) FROM budgets WHERE category_id = ?)
                    + (SELECT COUNT(*) FROM recurring_transactions WHERE category_id = ?)""",
            (category_id, category_id, category_id),
        ).fetchone()[0]
        if usage:
            raise ValueError("Cette catégorie est utilisée et ne peut pas être supprimée.")
        with self.conn:
            self.conn.execute("DELETE FROM categories WHERE id = ?", (category_id,))
        return True

    # ------------------------------------------------------------------
    # Transactions
    # ------------------------------------------------------------------
    _TXN_SELECT = """
        SELECT t.*, c.name AS category_name, c.icon AS category_icon,
               c.color AS category_color
        FROM transactions t
        JOIN categories c ON c.id = t.category_id
    """

    def add_transaction(self, txn_type, amount_minor, date, category_id,
                        description="", payment_method="Espèces", note="",
                        recurring_id=None, occurrence_key=None,
                        ignore_duplicate=False):
        if txn_type not in ("income", "expense"):
            raise ValueError("Type de transaction invalide.")
        amount_minor = int(amount_minor)
        if amount_minor <= 0:
            raise ValueError("Le montant doit être supérieur à zéro.")
        date_iso = self._validate_date(date)
        self._category_for_type(category_id, txn_type)
        description = self._clean_text(description, 120)
        note = self._clean_text(note, 500)
        if payment_method not in PAYMENT_METHODS:
            payment_method = self._clean_text(payment_method, 40) or "Espèces"
        timestamp = now_iso()
        sql = """
            INSERT INTO transactions
            (type, amount_minor, date, category_id, description,
             payment_method, note, recurring_id, occurrence_key,
             created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        if ignore_duplicate and recurring_id is not None and occurrence_key:
            sql = sql.replace("INSERT INTO", "INSERT OR IGNORE INTO")
        with self.conn:
            cursor = self.conn.execute(sql, (
                txn_type, amount_minor, date_iso, category_id, description,
                payment_method, note, recurring_id, occurrence_key,
                timestamp, timestamp,
            ))
            if cursor.rowcount == 0:
                return None
            return cursor.lastrowid

    def update_transaction(self, txn_id, **fields):
        current = self.get_transaction(txn_id)
        if not current:
            return False
        allowed = ("type", "amount_minor", "date", "category_id",
                   "description", "payment_method", "note")
        merged = {key: current[key] for key in allowed}
        for key, value in fields.items():
            if key in allowed:
                merged[key] = value
        if merged["type"] not in ("income", "expense"):
            raise ValueError("Type de transaction invalide.")
        merged["amount_minor"] = int(merged["amount_minor"])
        if merged["amount_minor"] <= 0:
            raise ValueError("Le montant doit être supérieur à zéro.")
        merged["date"] = self._validate_date(merged["date"])
        self._category_for_type(merged["category_id"], merged["type"])
        merged["description"] = self._clean_text(merged["description"], 120)
        merged["note"] = self._clean_text(merged["note"], 500)
        if not merged["payment_method"]:
            merged["payment_method"] = "Espèces"
        with self.conn:
            self.conn.execute(
                """UPDATE transactions SET
                   type = ?, amount_minor = ?, date = ?, category_id = ?,
                   description = ?, payment_method = ?, note = ?, updated_at = ?
                   WHERE id = ?""",
                (merged["type"], merged["amount_minor"], merged["date"],
                 merged["category_id"], merged["description"],
                 merged["payment_method"], merged["note"], now_iso(), txn_id),
            )
        return True

    def delete_transaction(self, txn_id):
        with self.conn:
            cursor = self.conn.execute("DELETE FROM transactions WHERE id = ?", (txn_id,))
            return cursor.rowcount > 0

    def get_transaction(self, txn_id):
        row = self.conn.execute(
            self._TXN_SELECT + " WHERE t.id = ?", (txn_id,)
        ).fetchone()
        return dict(row) if row else None

    def _transaction_filters(self, txn_type=None, start=None, end=None,
                             category_id=None, search=None):
        clauses = []
        params = []
        if txn_type:
            clauses.append("t.type = ?")
            params.append(txn_type)
        if start:
            clauses.append("t.date >= ?")
            params.append(self._validate_date(start))
        if end:
            clauses.append("t.date <= ?")
            params.append(self._validate_date(end))
        if category_id:
            clauses.append("t.category_id = ?")
            params.append(category_id)
        if search:
            like = "%" + str(search).strip() + "%"
            clauses.append("(t.description LIKE ? OR c.name LIKE ? OR t.note LIKE ? "
                           "OR t.payment_method LIKE ?)")
            params.extend([like, like, like, like])
        where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
        return where, params

    def list_transactions(self, txn_type=None, start=None, end=None,
                          category_id=None, search=None, limit=None, offset=0):
        where, params = self._transaction_filters(
            txn_type, start, end, category_id, search
        )
        sql = self._TXN_SELECT + where + " ORDER BY t.date DESC, t.id DESC"
        if limit is not None:
            sql += " LIMIT ? OFFSET ?"
            params = params + [int(limit), int(offset)]
        return [dict(r) for r in self.conn.execute(sql, params).fetchall()]

    def count_transactions(self, txn_type=None, start=None, end=None,
                           category_id=None, search=None):
        where, params = self._transaction_filters(
            txn_type, start, end, category_id, search
        )
        sql = ("SELECT COUNT(*) FROM transactions t JOIN categories c "
               "ON c.id = t.category_id" + where)
        return int(self.conn.execute(sql, params).fetchone()[0])

    def sum_transactions(self, txn_type=None, start=None, end=None,
                         category_id=None):
        where, params = self._transaction_filters(
            txn_type, start, end, category_id, None
        )
        sql = ("SELECT COALESCE(SUM(t.amount_minor), 0) FROM transactions t "
               "JOIN categories c ON c.id = t.category_id" + where)
        return int(self.conn.execute(sql, params).fetchone()[0])

    def totals_by_type(self, start=None, end=None):
        sql = "SELECT type, COALESCE(SUM(amount_minor), 0) AS total FROM transactions"
        params = []
        clauses = []
        if start:
            clauses.append("date >= ?")
            params.append(self._validate_date(start))
        if end:
            clauses.append("date <= ?")
            params.append(self._validate_date(end))
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        sql += " GROUP BY type"
        result = {"income": 0, "expense": 0}
        for row in self.conn.execute(sql, params).fetchall():
            result[row["type"]] = int(row["total"])
        return result

    def category_totals(self, txn_type, start=None, end=None):
        where, params = self._transaction_filters(txn_type, start, end, None, None)
        sql = (
            "SELECT c.id AS category_id, c.name AS name, c.icon AS icon, "
            "c.color AS color, COALESCE(SUM(t.amount_minor), 0) AS total_minor, "
            "COUNT(t.id) AS count FROM transactions t "
            "JOIN categories c ON c.id = t.category_id" + where +
            " GROUP BY c.id HAVING total_minor > 0 ORDER BY total_minor DESC"
        )
        return [dict(r) for r in self.conn.execute(sql, params).fetchall()]

    def transactions_by_day(self, txn_type=None, start=None, end=None):
        where, params = self._transaction_filters(txn_type, start, end, None, None)
        sql = (
            "SELECT t.date AS date, COALESCE(SUM(t.amount_minor), 0) AS total_minor "
            "FROM transactions t JOIN categories c ON c.id = t.category_id" + where +
            " GROUP BY t.date ORDER BY t.date"
        )
        return {r["date"]: int(r["total_minor"])
                for r in self.conn.execute(sql, params).fetchall()}

    # ------------------------------------------------------------------
    # Budgets
    # ------------------------------------------------------------------
    def upsert_budget(self, year, month, category_id, limit_minor):
        year, month, limit_minor = int(year), int(month), int(limit_minor)
        if not 2000 <= year <= 2100:
            raise ValueError("Année invalide.")
        if not 1 <= month <= 12:
            raise ValueError("Mois invalide.")
        if limit_minor <= 0:
            raise ValueError("Le plafond du budget doit être supérieur à zéro.")
        category = self._get_category(category_id)
        if not category:
            raise ValueError("Catégorie introuvable.")
        if category["type"] != "expense":
            raise ValueError("Un budget ne peut concerner qu'une catégorie de dépenses.")
        timestamp = now_iso()
        with self.conn:
            self.conn.execute(
                """INSERT INTO budgets
                   (year, month, category_id, limit_minor, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?)
                   ON CONFLICT(year, month, category_id) DO UPDATE SET
                   limit_minor = excluded.limit_minor,
                   updated_at = excluded.updated_at""",
                (year, month, category_id, limit_minor, timestamp, timestamp),
            )
        row = self.conn.execute(
            "SELECT id FROM budgets WHERE year = ? AND month = ? AND category_id = ?",
            (year, month, category_id),
        ).fetchone()
        return row["id"]

    def get_budget(self, budget_id):
        row = self.conn.execute(
            """SELECT b.*, c.name AS category_name, c.icon AS category_icon,
                      c.color AS category_color
               FROM budgets b JOIN categories c ON c.id = b.category_id
               WHERE b.id = ?""",
            (budget_id,),
        ).fetchone()
        return dict(row) if row else None

    def delete_budget(self, budget_id):
        with self.conn:
            cursor = self.conn.execute("DELETE FROM budgets WHERE id = ?", (budget_id,))
            return cursor.rowcount > 0

    def budget_status(self, year, month):
        start, end = month_bounds(year, month)
        rows = self.conn.execute(
            """SELECT b.id, b.year, b.month, b.category_id, b.limit_minor,
                      c.name AS category_name, c.icon AS category_icon,
                      c.color AS category_color,
                      COALESCE((
                          SELECT SUM(t.amount_minor) FROM transactions t
                          WHERE t.type = 'expense' AND t.category_id = b.category_id
                            AND t.date >= ? AND t.date <= ?
                      ), 0) AS spent_minor
               FROM budgets b
               JOIN categories c ON c.id = b.category_id
               WHERE b.year = ? AND b.month = ?
               ORDER BY c.name COLLATE NOCASE""",
            (start, end, int(year), int(month)),
        ).fetchall()
        result = []
        for row in rows:
            item = dict(row)
            item["remaining_minor"] = int(item["limit_minor"]) - int(item["spent_minor"])
            item["percent"] = percent(item["spent_minor"], item["limit_minor"])
            result.append(item)
        return result

    def budget_totals(self, year, month):
        items = self.budget_status(year, month)
        limit = sum(int(i["limit_minor"]) for i in items)
        spent = sum(int(i["spent_minor"]) for i in items)
        return {
            "limit_minor": limit,
            "spent_minor": spent,
            "remaining_minor": limit - spent,
            "percent": percent(spent, limit),
            "count": len(items),
        }

    def budget_months(self):
        rows = self.conn.execute(
            "SELECT DISTINCT year, month FROM budgets ORDER BY year DESC, month DESC"
        ).fetchall()
        return [(r["year"], r["month"]) for r in rows]

    # ------------------------------------------------------------------
    # Épargne
    # ------------------------------------------------------------------
    _GOAL_SELECT = """
        SELECT g.*, COALESCE((
            SELECT SUM(s.amount_minor) FROM savings_transactions s
            WHERE s.goal_id = g.id
        ), 0) AS saved_minor
        FROM savings_goals g
    """

    @staticmethod
    def _decorate_goal(goal):
        goal = dict(goal)
        goal["progress"] = percent(goal["saved_minor"], goal["target_minor"])
        return goal

    def add_savings_goal(self, name, target_minor, deadline=None, note=""):
        name = self._clean_text(name, 80, "Nom")
        if not name:
            raise ValueError("Le nom de l'objectif est obligatoire.")
        target_minor = int(target_minor)
        if target_minor <= 0:
            raise ValueError("Le montant cible doit être supérieur à zéro.")
        deadline_iso = self._validate_date(deadline, "Date limite") if deadline else None
        timestamp = now_iso()
        with self.conn:
            cursor = self.conn.execute(
                """INSERT INTO savings_goals
                   (name, target_minor, deadline, note, archived, created_at, updated_at)
                   VALUES (?, ?, ?, ?, 0, ?, ?)""",
                (name, target_minor, deadline_iso, self._clean_text(note, 500),
                 timestamp, timestamp),
            )
            return cursor.lastrowid

    def update_savings_goal(self, goal_id, **fields):
        current = self.get_goal(goal_id)
        if not current:
            return False
        allowed = ("name", "target_minor", "deadline", "note", "archived")
        merged = {key: current[key] for key in allowed}
        for key, value in fields.items():
            if key in allowed:
                merged[key] = value
        merged["name"] = self._clean_text(merged["name"], 80, "Nom")
        if not merged["name"]:
            raise ValueError("Le nom de l'objectif est obligatoire.")
        merged["target_minor"] = int(merged["target_minor"])
        if merged["target_minor"] <= 0:
            raise ValueError("Le montant cible doit être supérieur à zéro.")
        merged["deadline"] = (
            self._validate_date(merged["deadline"], "Date limite")
            if merged["deadline"] else None
        )
        merged["note"] = self._clean_text(merged["note"], 500)
        merged["archived"] = 1 if merged["archived"] else 0
        with self.conn:
            self.conn.execute(
                """UPDATE savings_goals SET name = ?, target_minor = ?, deadline = ?,
                   note = ?, archived = ?, updated_at = ? WHERE id = ?""",
                (merged["name"], merged["target_minor"], merged["deadline"],
                 merged["note"], merged["archived"], now_iso(), goal_id),
            )
        return True

    def delete_savings_goal(self, goal_id):
        with self.conn:
            cursor = self.conn.execute("DELETE FROM savings_goals WHERE id = ?", (goal_id,))
            return cursor.rowcount > 0

    def get_goal(self, goal_id):
        row = self.conn.execute(
            self._GOAL_SELECT + " WHERE g.id = ?", (goal_id,)
        ).fetchone()
        return self._decorate_goal(row) if row else None

    def list_goals(self, include_archived=False):
        sql = self._GOAL_SELECT
        if not include_archived:
            sql += " WHERE g.archived = 0"
        sql += " ORDER BY g.archived ASC, (g.deadline IS NULL), g.deadline ASC, g.id DESC"
        return [self._decorate_goal(r) for r in self.conn.execute(sql).fetchall()]

    def goal_saved(self, goal_id):
        row = self.conn.execute(
            "SELECT COALESCE(SUM(amount_minor), 0) FROM savings_transactions WHERE goal_id = ?",
            (goal_id,),
        ).fetchone()
        return int(row[0])

    def add_savings_txn(self, goal_id, amount_minor, date, note=""):
        goal = self.get_goal(goal_id)
        if not goal:
            raise ValueError("Objectif d'épargne introuvable.")
        amount_minor = int(amount_minor)
        if amount_minor == 0:
            raise ValueError("Le montant doit être différent de zéro.")
        if amount_minor < 0 and abs(amount_minor) > int(goal["saved_minor"]):
            raise ValueError("Le retrait dépasse l'épargne disponible sur cet objectif.")
        date_iso = self._validate_date(date)
        with self.conn:
            cursor = self.conn.execute(
                """INSERT INTO savings_transactions
                   (goal_id, amount_minor, date, note, created_at)
                   VALUES (?, ?, ?, ?, ?)""",
                (goal_id, amount_minor, date_iso, self._clean_text(note, 300), now_iso()),
            )
            return cursor.lastrowid

    def update_savings_txn(self, txn_id, amount_minor=None, date=None, note=None):
        row = self.conn.execute(
            "SELECT * FROM savings_transactions WHERE id = ?", (txn_id,)
        ).fetchone()
        if not row:
            return False
        current = dict(row)
        new_amount = current["amount_minor"] if amount_minor is None else int(amount_minor)
        if new_amount == 0:
            raise ValueError("Le montant doit être différent de zéro.")
        others = self.conn.execute(
            "SELECT COALESCE(SUM(amount_minor), 0) FROM savings_transactions "
            "WHERE goal_id = ? AND id <> ?",
            (current["goal_id"], txn_id),
        ).fetchone()[0]
        if new_amount < 0 and abs(new_amount) > int(others):
            raise ValueError("Le retrait dépasse l'épargne disponible sur cet objectif.")
        new_date = self._validate_date(current["date"] if date is None else date)
        new_note = current["note"] if note is None else self._clean_text(note, 300)
        with self.conn:
            self.conn.execute(
                """UPDATE savings_transactions SET amount_minor = ?, date = ?, note = ?
                   WHERE id = ?""",
                (new_amount, new_date, new_note, txn_id),
            )
        return True

    def delete_savings_txn(self, txn_id):
        with self.conn:
            cursor = self.conn.execute(
                "DELETE FROM savings_transactions WHERE id = ?", (txn_id,)
            )
            return cursor.rowcount > 0

    def list_savings_txns(self, goal_id=None, start=None, end=None, limit=None):
        clauses, params = [], []
        if goal_id is not None:
            clauses.append("s.goal_id = ?")
            params.append(goal_id)
        if start:
            clauses.append("s.date >= ?")
            params.append(self._validate_date(start))
        if end:
            clauses.append("s.date <= ?")
            params.append(self._validate_date(end))
        where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
        sql = (
            "SELECT s.*, g.name AS goal_name FROM savings_transactions s "
            "JOIN savings_goals g ON g.id = s.goal_id" + where +
            " ORDER BY s.date DESC, s.id DESC"
        )
        if limit is not None:
            sql += " LIMIT ?"
            params = params + [int(limit)]
        return [dict(r) for r in self.conn.execute(sql, params).fetchall()]

    def sum_savings(self, start=None, end=None):
        clauses, params = [], []
        if start:
            clauses.append("date >= ?")
            params.append(self._validate_date(start))
        if end:
            clauses.append("date <= ?")
            params.append(self._validate_date(end))
        where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
        row = self.conn.execute(
            "SELECT COALESCE(SUM(amount_minor), 0) FROM savings_transactions" + where,
            params,
        ).fetchone()
        return int(row[0])

    def total_saved(self):
        return self.sum_savings()

    def savings_by_day(self, start=None, end=None):
        clauses, params = [], []
        if start:
            clauses.append("date >= ?")
            params.append(self._validate_date(start))
        if end:
            clauses.append("date <= ?")
            params.append(self._validate_date(end))
        where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
        sql = ("SELECT date, SUM(amount_minor) AS total FROM savings_transactions" +
               where + " GROUP BY date ORDER BY date")
        return {r["date"]: int(r["total"]) for r in self.conn.execute(sql, params).fetchall()}

    # ------------------------------------------------------------------
    # Dettes et créances
    # ------------------------------------------------------------------
    _DEBT_SELECT = """
        SELECT d.*, COALESCE((
            SELECT SUM(p.amount_minor) FROM debt_payments p
            WHERE p.debt_id = d.id
        ), 0) AS paid_minor
        FROM debts d
    """

    @staticmethod
    def _decorate_debt(debt):
        debt = dict(debt)
        debt["paid_minor"] = int(debt["paid_minor"])
        debt["remaining_minor"] = max(int(debt["principal_minor"]) - debt["paid_minor"], 0)
        debt["progress"] = percent(debt["paid_minor"], debt["principal_minor"])
        return debt

    def add_debt(self, direction, counterparty, principal_minor, due_date, note=""):
        if direction not in ("payable", "receivable"):
            raise ValueError("Sens de la dette invalide.")
        counterparty = self._clean_text(counterparty, 100, "Tiers")
        if not counterparty:
            raise ValueError("Le nom du créancier ou du débiteur est obligatoire.")
        principal_minor = int(principal_minor)
        if principal_minor <= 0:
            raise ValueError("Le montant doit être supérieur à zéro.")
        due_iso = self._validate_date(due_date, "Date d'échéance")
        timestamp = now_iso()
        with self.conn:
            cursor = self.conn.execute(
                """INSERT INTO debts
                   (direction, counterparty, principal_minor, due_date, status,
                    note, created_at, updated_at)
                   VALUES (?, ?, ?, ?, 'open', ?, ?, ?)""",
                (direction, counterparty, principal_minor, due_iso,
                 self._clean_text(note, 500), timestamp, timestamp),
            )
            return cursor.lastrowid

    def update_debt(self, debt_id, **fields):
        current = self.get_debt(debt_id)
        if not current:
            return False
        allowed = ("direction", "counterparty", "principal_minor", "due_date",
                   "status", "note")
        merged = {key: current[key] for key in allowed}
        for key, value in fields.items():
            if key in allowed:
                merged[key] = value
        if merged["direction"] not in ("payable", "receivable"):
            raise ValueError("Sens de la dette invalide.")
        merged["counterparty"] = self._clean_text(merged["counterparty"], 100, "Tiers")
        if not merged["counterparty"]:
            raise ValueError("Le nom du créancier ou du débiteur est obligatoire.")
        merged["principal_minor"] = int(merged["principal_minor"])
        if merged["principal_minor"] <= 0:
            raise ValueError("Le montant doit être supérieur à zéro.")
        if merged["principal_minor"] < int(current["paid_minor"]):
            raise ValueError("Le montant initial ne peut pas être inférieur aux remboursements déjà enregistrés.")
        merged["due_date"] = self._validate_date(merged["due_date"], "Date d'échéance")
        if merged["status"] not in ("open", "settled"):
            raise ValueError("Statut de dette invalide.")
        merged["note"] = self._clean_text(merged["note"], 500)
        with self.conn:
            self.conn.execute(
                """UPDATE debts SET direction = ?, counterparty = ?, principal_minor = ?,
                   due_date = ?, status = ?, note = ?, updated_at = ? WHERE id = ?""",
                (merged["direction"], merged["counterparty"], merged["principal_minor"],
                 merged["due_date"], merged["status"], merged["note"],
                 now_iso(), debt_id),
            )
        return True

    def delete_debt(self, debt_id):
        with self.conn:
            cursor = self.conn.execute("DELETE FROM debts WHERE id = ?", (debt_id,))
            return cursor.rowcount > 0

    def get_debt(self, debt_id):
        row = self.conn.execute(
            self._DEBT_SELECT + " WHERE d.id = ?", (debt_id,)
        ).fetchone()
        return self._decorate_debt(row) if row else None

    def list_debts(self, direction=None, status=None, include_settled=True):
        clauses, params = [], []
        if direction:
            clauses.append("d.direction = ?")
            params.append(direction)
        if status:
            clauses.append("d.status = ?")
            params.append(status)
        elif not include_settled:
            clauses.append("d.status = 'open'")
        where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
        sql = self._DEBT_SELECT + where + " ORDER BY d.status = 'settled', d.due_date ASC, d.id DESC"
        return [self._decorate_debt(r) for r in self.conn.execute(sql, params).fetchall()]

    def add_debt_payment(self, debt_id, amount_minor, date, note=""):
        debt = self.get_debt(debt_id)
        if not debt:
            raise ValueError("Dette introuvable.")
        if debt["status"] == "settled":
            raise ValueError("Cette dette est déjà marquée comme réglée.")
        amount_minor = int(amount_minor)
        if amount_minor <= 0:
            raise ValueError("Le montant du remboursement doit être supérieur à zéro.")
        remaining = int(debt["principal_minor"]) - int(debt["paid_minor"])
        if amount_minor > remaining:
            raise ValueError("Le remboursement dépasse le solde restant.")
        date_iso = self._validate_date(date)
        timestamp = now_iso()
        new_paid = int(debt["paid_minor"]) + amount_minor
        status = "settled" if new_paid >= int(debt["principal_minor"]) else "open"
        with self.conn:
            cursor = self.conn.execute(
                """INSERT INTO debt_payments (debt_id, amount_minor, date, note, created_at)
                   VALUES (?, ?, ?, ?, ?)""",
                (debt_id, amount_minor, date_iso, self._clean_text(note, 300), timestamp),
            )
            self.conn.execute(
                "UPDATE debts SET status = ?, updated_at = ? WHERE id = ?",
                (status, timestamp, debt_id),
            )
            return cursor.lastrowid

    def delete_debt_payment(self, payment_id):
        row = self.conn.execute(
            "SELECT * FROM debt_payments WHERE id = ?", (payment_id,)
        ).fetchone()
        if not row:
            return False
        payment = dict(row)
        debt_id = payment["debt_id"]
        with self.conn:
            self.conn.execute("DELETE FROM debt_payments WHERE id = ?", (payment_id,))
            debt = self.get_debt(debt_id)
            if debt:
                status = "settled" if debt["remaining_minor"] <= 0 else "open"
                self.conn.execute(
                    "UPDATE debts SET status = ?, updated_at = ? WHERE id = ?",
                    (status, now_iso(), debt_id),
                )
        return True

    def list_debt_payments(self, debt_id):
        return [dict(r) for r in self.conn.execute(
            "SELECT * FROM debt_payments WHERE debt_id = ? ORDER BY date DESC, id DESC",
            (debt_id,),
        ).fetchall()]

    def set_debt_status(self, debt_id, status):
        if status not in ("open", "settled"):
            raise ValueError("Statut de dette invalide.")
        with self.conn:
            cursor = self.conn.execute(
                "UPDATE debts SET status = ?, updated_at = ? WHERE id = ?",
                (status, now_iso(), debt_id),
            )
            return cursor.rowcount > 0

    def debt_totals(self, direction=None):
        result = {"principal_minor": 0, "paid_minor": 0, "remaining_minor": 0}
        for debt in self.list_debts(direction=direction):
            if debt["status"] != "open":
                continue
            result["principal_minor"] += int(debt["principal_minor"])
            result["paid_minor"] += int(debt["paid_minor"])
            result["remaining_minor"] += int(debt["remaining_minor"])
        return result

    # ------------------------------------------------------------------
    # Transactions récurrentes
    # ------------------------------------------------------------------
    def _validate_recurring(self, data):
        if data["type"] not in ("income", "expense"):
            raise ValueError("Type de transaction invalide.")
        data["amount_minor"] = int(data["amount_minor"])
        if data["amount_minor"] <= 0:
            raise ValueError("Le montant doit être supérieur à zéro.")
        self._category_for_type(data["category_id"], data["type"])
        if data["frequency"] not in ("daily", "weekly", "monthly", "yearly"):
            raise ValueError("Fréquence invalide.")
        data["start_date"] = self._validate_date(data["start_date"], "Date de début")
        data["next_date"] = self._validate_date(data.get("next_date") or data["start_date"])
        if data.get("end_date"):
            data["end_date"] = self._validate_date(data["end_date"], "Date de fin")
            if data["end_date"] < data["start_date"]:
                raise ValueError("La date de fin doit être après la date de début.")
        else:
            data["end_date"] = None
        data["description"] = self._clean_text(data.get("description"), 120)
        data["payment_method"] = data.get("payment_method") or "Espèces"
        data["active"] = 1 if data.get("active", 1) else 0
        return data

    def add_recurring(self, txn_type, amount_minor, category_id, description,
                      payment_method, frequency, start_date, end_date=None,
                      active=1, next_date=None):
        data = self._validate_recurring({
            "type": txn_type, "amount_minor": amount_minor,
            "category_id": category_id, "description": description,
            "payment_method": payment_method, "frequency": frequency,
            "start_date": start_date, "end_date": end_date,
            "active": active, "next_date": next_date or start_date,
        })
        timestamp = now_iso()
        with self.conn:
            cursor = self.conn.execute(
                """INSERT INTO recurring_transactions
                   (type, amount_minor, category_id, description, payment_method,
                    frequency, start_date, next_date, end_date, active,
                    created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (data["type"], data["amount_minor"], data["category_id"],
                 data["description"], data["payment_method"], data["frequency"],
                 data["start_date"], data["next_date"], data["end_date"],
                 data["active"], timestamp, timestamp),
            )
            return cursor.lastrowid

    def update_recurring(self, recurring_id, **fields):
        current = self.get_recurring(recurring_id)
        if not current:
            return False
        allowed = ("type", "amount_minor", "category_id", "description",
                   "payment_method", "frequency", "start_date", "end_date",
                   "active", "next_date")
        merged = {key: current[key] for key in allowed}
        for key, value in fields.items():
            if key in allowed:
                merged[key] = value
        schedule_changed = any(k in fields for k in ("start_date", "frequency"))
        if not merged.get("next_date"):
            merged["next_date"] = merged["start_date"]
        data = self._validate_recurring(merged)
        if schedule_changed:
            data["next_date"] = data["start_date"]
        with self.conn:
            self.conn.execute(
                """UPDATE recurring_transactions SET
                   type = ?, amount_minor = ?, category_id = ?, description = ?,
                   payment_method = ?, frequency = ?, start_date = ?, next_date = ?,
                   end_date = ?, active = ?, updated_at = ?
                   WHERE id = ?""",
                (data["type"], data["amount_minor"], data["category_id"],
                 data["description"], data["payment_method"], data["frequency"],
                 data["start_date"], data["next_date"], data["end_date"],
                 data["active"], now_iso(), recurring_id),
            )
        return True

    def set_recurring_next_date(self, recurring_id, next_date, active=None):
        next_iso = self._validate_date(next_date)
        with self.conn:
            if active is None:
                self.conn.execute(
                    "UPDATE recurring_transactions SET next_date = ?, updated_at = ? WHERE id = ?",
                    (next_iso, now_iso(), recurring_id),
                )
            else:
                self.conn.execute(
                    "UPDATE recurring_transactions SET next_date = ?, active = ?, updated_at = ? WHERE id = ?",
                    (next_iso, 1 if active else 0, now_iso(), recurring_id),
                )

    def set_recurring_active(self, recurring_id, active):
        with self.conn:
            cursor = self.conn.execute(
                "UPDATE recurring_transactions SET active = ?, updated_at = ? WHERE id = ?",
                (1 if active else 0, now_iso(), recurring_id),
            )
            return cursor.rowcount > 0

    def delete_recurring(self, recurring_id):
        with self.conn:
            cursor = self.conn.execute(
                "DELETE FROM recurring_transactions WHERE id = ?", (recurring_id,)
            )
            return cursor.rowcount > 0

    def get_recurring(self, recurring_id):
        row = self.conn.execute(
            """SELECT r.*, c.name AS category_name, c.icon AS category_icon,
                      c.color AS category_color
               FROM recurring_transactions r
               JOIN categories c ON c.id = r.category_id
               WHERE r.id = ?""",
            (recurring_id,),
        ).fetchone()
        return dict(row) if row else None

    def list_recurring(self, active_only=False):
        sql = """SELECT r.*, c.name AS category_name, c.icon AS category_icon,
                        c.color AS category_color
                 FROM recurring_transactions r
                 JOIN categories c ON c.id = r.category_id"""
        if active_only:
            sql += " WHERE r.active = 1"
        sql += " ORDER BY r.active DESC, r.next_date ASC, r.id DESC"
        return [dict(r) for r in self.conn.execute(sql).fetchall()]

    def due_recurring(self, up_to_date):
        up_to = self._validate_date(up_to_date)
        rows = self.conn.execute(
            """SELECT r.*, c.name AS category_name, c.icon AS category_icon,
                      c.color AS category_color
               FROM recurring_transactions r
               JOIN categories c ON c.id = r.category_id
               WHERE r.active = 1 AND r.next_date <= ?
                 AND (r.end_date IS NULL OR r.next_date <= r.end_date)
               ORDER BY r.next_date ASC, r.id ASC""",
            (up_to,),
        ).fetchall()
        return [dict(r) for r in rows]

    # ------------------------------------------------------------------
    # Paramètres
    # ------------------------------------------------------------------
    def get_setting(self, key, default=None):
        row = self.conn.execute(
            "SELECT value FROM settings WHERE key = ?", (key,)
        ).fetchone()
        if row is not None:
            return row["value"]
        if default is not None:
            return default
        return DEFAULT_SETTINGS.get(key)

    def set_setting(self, key, value):
        with self.conn:
            self.conn.execute(
                """INSERT INTO settings (key, value, updated_at) VALUES (?, ?, ?)
                   ON CONFLICT(key) DO UPDATE SET value = excluded.value,
                   updated_at = excluded.updated_at""",
                (str(key), str(value), now_iso()),
            )

    def set_settings(self, values):
        timestamp = now_iso()
        with self.conn:
            for key, value in values.items():
                self.conn.execute(
                    """INSERT INTO settings (key, value, updated_at) VALUES (?, ?, ?)
                       ON CONFLICT(key) DO UPDATE SET value = excluded.value,
                       updated_at = excluded.updated_at""",
                    (str(key), str(value), timestamp),
                )

    def get_settings(self):
        return {r["key"]: r["value"]
                for r in self.conn.execute("SELECT key, value FROM settings").fetchall()}

    def get_bool(self, key, default=False):
        value = self.get_setting(key)
        if value is None:
            return default
        return str(value).strip().lower() in ("1", "true", "yes", "on")

    def get_int(self, key, default=0):
        try:
            return int(self.get_setting(key))
        except (TypeError, ValueError):
            return default

    # ------------------------------------------------------------------
    # Journal des notifications
    # ------------------------------------------------------------------
    def was_notified(self, key):
        row = self.conn.execute(
            "SELECT 1 FROM notification_log WHERE key = ?", (key,)
        ).fetchone()
        return row is not None

    def log_notification(self, key):
        with self.conn:
            self.conn.execute(
                "INSERT OR REPLACE INTO notification_log (key, created_at) VALUES (?, ?)",
                (key, now_iso()),
            )

    # ------------------------------------------------------------------
    # Sauvegarde / restauration
    # ------------------------------------------------------------------
    def export_data(self):
        tables = {}
        for table in migrations.table_names():
            rows = self.conn.execute(f"SELECT * FROM {table}").fetchall()
            tables[table] = [dict(r) for r in rows]
        return {"schema_version": migrations.SCHEMA_VERSION, "tables": tables}

    def import_data(self, payload):
        if not isinstance(payload, dict) or not isinstance(payload.get("tables"), dict):
            raise ValueError("Format de sauvegarde invalide.")
        tables = payload["tables"]
        required = set(migrations.table_names())
        provided = set(tables.keys())
        unknown = provided - required
        if unknown:
            raise ValueError("Sauvegarde invalide : tables inconnues.")
        missing = required - provided
        if missing:
            raise ValueError("Sauvegarde incomplète : tables manquantes.")
        for table, rows in tables.items():
            if not isinstance(rows, list):
                raise ValueError("Sauvegarde invalide : format de table incorrect.")
            for row in rows:
                if not isinstance(row, dict):
                    raise ValueError("Sauvegarde invalide : ligne incorrecte.")

        try:
            with self.conn:
                for table in migrations.delete_order():
                    self.conn.execute(f"DELETE FROM {table}")
                for table in migrations.table_names():
                    columns = [r["name"] for r in self.conn.execute(
                        f"PRAGMA table_info({table})").fetchall()]
                    column_set = set(columns)
                    for row in tables[table]:
                        unknown_cols = set(row.keys()) - column_set
                        if unknown_cols:
                            raise ValueError("Sauvegarde invalide : colonne inconnue.")
                        keys = [c for c in columns if c in row]
                        if not keys:
                            continue
                        placeholders = ", ".join("?" for _ in keys)
                        self.conn.execute(
                            f"INSERT INTO {table} ({', '.join(keys)}) VALUES ({placeholders})",
                            [row[k] for k in keys],
                        )
                self.conn.execute(
                    "INSERT OR IGNORE INTO settings (key, value, updated_at) VALUES (?, ?, ?)",
                    ("onboarding_done", "1", now_iso()),
                )
        except sqlite3.Error as exc:
            raise ValueError("Sauvegarde invalide ou corrompue : " + str(exc))
        except ValueError:
            raise

    def reset_all_data(self, keep_settings=True):
        with self.conn:
            for table in migrations.delete_order():
                if table == "settings" and keep_settings:
                    continue
                self.conn.execute(f"DELETE FROM {table}")
            cleared = [t for t in migrations.table_names()
                       if not (keep_settings and t == "settings")]
            placeholders = ", ".join("?" for _ in cleared)
            self.conn.execute(
                f"DELETE FROM sqlite_sequence WHERE name IN ({placeholders})",
                cleared,
            ) if cleared else None
            self._seed_defaults(self.conn)
            if keep_settings:
                self.conn.execute(
                    "INSERT OR REPLACE INTO settings (key, value, updated_at) VALUES (?, ?, ?)",
                    ("masked", "0", now_iso()),
                )

    # ------------------------------------------------------------------
    # Statistiques utiles
    # ------------------------------------------------------------------
    def first_transaction_date(self):
        row = self.conn.execute("SELECT MIN(date) FROM transactions").fetchone()
        return row[0] if row and row[0] else None

    def list_debt_payments_between(self, start, end):
        return [dict(r) for r in self.conn.execute(
            """SELECT p.*, d.counterparty, d.direction
               FROM debt_payments p JOIN debts d ON d.id = p.debt_id
               WHERE p.date >= ? AND p.date <= ?
               ORDER BY p.date ASC, p.id ASC""",
            (self._validate_date(start), self._validate_date(end)),
        ).fetchall()]

    def monthly_totals_map(self, start, end):
        """Retourne {mois: {'income': x, 'expense': y, 'savings': z}} pour une plage."""
        result = {}
        for row in self.conn.execute(
            """SELECT substr(date, 1, 7) AS month, type,
                      COALESCE(SUM(amount_minor), 0) AS total
               FROM transactions WHERE date >= ? AND date <= ?
               GROUP BY substr(date, 1, 7), type""",
            (self._validate_date(start), self._validate_date(end)),
        ).fetchall():
            bucket = result.setdefault(row["month"], {"income": 0, "expense": 0, "savings": 0})
            bucket[row["type"]] = int(row["total"])
        for row in self.conn.execute(
            """SELECT substr(date, 1, 7) AS month,
                      COALESCE(SUM(amount_minor), 0) AS total
               FROM savings_transactions WHERE date >= ? AND date <= ?
               GROUP BY substr(date, 1, 7)""",
            (self._validate_date(start), self._validate_date(end)),
        ).fetchall():
            bucket = result.setdefault(row["month"], {"income": 0, "expense": 0, "savings": 0})
            bucket["savings"] = int(row["total"])
        return result
