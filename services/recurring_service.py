"""Gestion des transactions récurrentes sans doublons."""

from datetime import date

from utils.dates import advance_recurring, parse_date


class RecurringService:
    MAX_ITERATIONS = 5000

    def __init__(self, db):
        self.db = db

    def process_due(self, today_value=None):
        """Crée les occurrences échues jusqu'à la date donnée.

        Retourne la liste des identifiants de transactions créées. Les
        occurrences déjà présentes (même clé) sont ignorées.
        """
        today = (parse_date(today_value) if today_value else date.today()).isoformat()
        created = []
        steps = 0
        due = self.db.due_recurring(today)
        for rec in due:
            if steps >= self.MAX_ITERATIONS:
                break
            current = dict(rec)
            guard = 0
            while (current["active"] and current["next_date"] <= today
                   and steps < self.MAX_ITERATIONS and guard < 10000):
                guard += 1
                if current["end_date"] and current["next_date"] > current["end_date"]:
                    self.db.set_recurring_next_date(
                        current["id"], current["next_date"], active=0
                    )
                    current["active"] = 0
                    break
                occurrence_key = f"{current['id']}:{current['next_date']}"
                txn_id = self.db.add_transaction(
                    current["type"],
                    current["amount_minor"],
                    current["next_date"],
                    current["category_id"],
                    description=current["description"],
                    payment_method=current["payment_method"],
                    note="",
                    recurring_id=current["id"],
                    occurrence_key=occurrence_key,
                    ignore_duplicate=True,
                )
                if txn_id:
                    created.append(txn_id)
                next_day = advance_recurring(
                    current["next_date"], current["frequency"],
                    anchor=current["start_date"],
                )
                end = current["end_date"]
                active = 1 if (end is None or next_day.isoformat() <= end) else 0
                self.db.set_recurring_next_date(
                    current["id"], next_day.isoformat(), active=active
                )
                current["next_date"] = next_day.isoformat()
                current["active"] = active
                steps += 1
        return created
