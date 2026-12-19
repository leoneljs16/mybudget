"""Notifications locales : alertes budget, échéances, épargne, rappels."""

import os
import sys
from datetime import date, datetime

from config import BUDGET_ALERT_THRESHOLDS
from utils.dates import parse_date
from utils.money import format_amount


def is_android():
    return hasattr(sys, "getandroidapilevel") or bool(os.environ.get("ANDROID_ARGUMENT"))


class NotificationService:
    def __init__(self, db, finance, settings):
        self.db = db
        self.finance = finance
        self.settings = settings

    # ------------------------------------------------------------------
    def request_permission(self):
        if not is_android():
            return False
        try:
            from android.permissions import request_permissions, Permission
            request_permissions([Permission.POST_NOTIFICATIONS])
            return True
        except Exception:
            return False

    def _send(self, title, message):
        if not is_android():
            return False
        try:
            from plyer import notification
            notification.notify(
                title=title,
                message=message,
                app_name="MyBudget",
                timeout=6,
            )
            return True
        except Exception:
            return False

    def _emit(self, key, title, message):
        if self.db.was_notified(key):
            return None
        if not self._send(title, message):
            return None
        self.db.log_notification(key)
        return {"key": key, "title": title, "message": message}

    def _money(self, minor):
        return format_amount(minor, self.settings.currency, masked=False)

    # ------------------------------------------------------------------
    def check_budget_alerts(self, today_value=None):
        if not self.settings.notif_budget:
            return []
        ref = parse_date(today_value) if today_value else date.today()
        year, month = ref.year, ref.month
        sent = []
        summary = self.finance.budget_summary(year, month)
        for item in summary["items"]:
            pct = item["percent"]
            for threshold in BUDGET_ALERT_THRESHOLDS:
                if pct < threshold:
                    continue
                key = f"budget:{item['id']}:{year}-{month:02d}:{threshold}"
                category = item["category_name"]
                if threshold >= 100:
                    title = "Budget dépassé" if pct > 100 else "Budget atteint"
                elif threshold >= 90:
                    title = "Budget presque épuisé"
                else:
                    title = "Alerte budget"
                message = (
                    f"{category} : {pct:.0f} % du budget consommé "
                    f"({self._money(item['spent_minor'])} / {self._money(item['limit_minor'])})."
                )
                result = self._emit(key, title, message)
                if result:
                    sent.append(result)
        return sent

    def check_savings_reached(self, today_value=None):
        if not self.settings.notif_savings:
            return []
        ref = parse_date(today_value) if today_value else date.today()
        sent = []
        for goal in self.db.list_goals(include_archived=False):
            if int(goal["saved_minor"]) < int(goal["target_minor"]):
                continue
            key = f"savings:{goal['id']}:{goal['target_minor']}"
            message = (
                f"L'objectif « {goal['name']} » est atteint : "
                f"{self._money(goal['saved_minor'])} épargnés sur "
                f"{self._money(goal['target_minor'])}."
            )
            result = self._emit(key, "Objectif d'épargne atteint", message)
            if result:
                sent.append(result)
        return sent

    def check_debt_reminders(self, today_value=None):
        if not self.settings.notif_debt:
            return []
        ref = parse_date(today_value) if today_value else date.today()
        sent = []
        for debt in self.db.list_debts(include_settled=False):
            if debt["status"] != "open":
                continue
            due = parse_date(debt["due_date"])
            days_left = (due - ref).days
            if days_left > 3:
                continue
            key = f"debt:{debt['id']}:{debt['due_date']}"
            if debt["direction"] == "payable":
                subject = f"à rembourser à {debt['counterparty']}"
            else:
                subject = f"à encaisser auprès de {debt['counterparty']}"
            if days_left < 0:
                title = "Échéance dépassée"
                when = f"en retard depuis {abs(days_left)} jour(s)"
            elif days_left == 0:
                title = "Échéance aujourd'hui"
                when = "aujourd'hui"
            else:
                title = "Échéance proche"
                when = f"dans {days_left} jour(s)"
            message = (
                f"{self._money(debt['remaining_minor'])} {subject} — échéance {when}."
            )
            result = self._emit(key, title, message)
            if result:
                sent.append(result)
        return sent

    def check_daily_reminder(self, today_value=None, now=None):
        if not self.settings.notif_reminder:
            return []
        moment = now if isinstance(now, datetime) else datetime.now()
        ref = parse_date(today_value) if today_value else moment.date()
        if moment.hour < 18:
            return []
        day = ref.isoformat()
        if self.db.count_transactions(start=day, end=day) > 0:
            return []
        key = f"reminder:{day}"
        result = self._emit(
            key,
            "Rappel de saisie",
            "N'oubliez pas de saisir vos dépenses et revenus du jour.",
        )
        return [result] if result else []

    def check_all(self, today_value=None, now=None, budget_only=False):
        if not self.settings.notifications_enabled:
            return []
        sent = []
        sent.extend(self.check_budget_alerts(today_value))
        if budget_only:
            return sent
        sent.extend(self.check_savings_reached(today_value))
        sent.extend(self.check_debt_reminders(today_value))
        sent.extend(self.check_daily_reminder(today_value, now))
        return sent
