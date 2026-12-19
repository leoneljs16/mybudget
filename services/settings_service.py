"""Accès typé aux paramètres de l'application."""

from config import DEFAULT_CURRENCY, DEFAULT_SETTINGS
from utils.money import CURRENCIES


class SettingsService:
    def __init__(self, db):
        self.db = db

    # --- devise / thème / confidentialité ---------------------------------
    @property
    def currency(self):
        value = self.db.get_setting("currency", DEFAULT_CURRENCY)
        return value if value in CURRENCIES else DEFAULT_CURRENCY

    @currency.setter
    def currency(self, code):
        if code not in CURRENCIES:
            raise ValueError("Devise non prise en charge.")
        self.db.set_setting("currency", code)

    @property
    def theme(self):
        value = self.db.get_setting("theme", "light")
        return value if value in ("light", "dark") else "light"

    @theme.setter
    def theme(self, value):
        if value not in ("light", "dark"):
            raise ValueError("Thème invalide.")
        self.db.set_setting("theme", value)

    @property
    def masked(self):
        return self.db.get_bool("masked", False)

    @masked.setter
    def masked(self, value):
        self.db.set_setting("masked", "1" if value else "0")

    @property
    def onboarding_done(self):
        return self.db.get_bool("onboarding_done", False)

    @onboarding_done.setter
    def onboarding_done(self, value):
        self.db.set_setting("onboarding_done", "1" if value else "0")

    # --- sécurité ----------------------------------------------------------
    @property
    def pin_hash(self):
        return self.db.get_setting("pin_hash", "") or ""

    @pin_hash.setter
    def pin_hash(self, value):
        self.db.set_setting("pin_hash", value or "")

    @property
    def has_pin(self):
        return bool(self.pin_hash)

    @property
    def auto_lock_minutes(self):
        try:
            return int(self.db.get_setting("auto_lock_minutes", 5))
        except (TypeError, ValueError):
            return 5

    @auto_lock_minutes.setter
    def auto_lock_minutes(self, minutes):
        self.db.set_setting("auto_lock_minutes", int(minutes))

    # --- notifications -----------------------------------------------------
    def _flag(self, key):
        return self.db.get_bool(key, DEFAULT_SETTINGS.get(key, "1") == "1")

    def _set_flag(self, key, value):
        self.db.set_setting(key, "1" if value else "0")

    @property
    def notifications_enabled(self):
        return self._flag("notifications_enabled")

    @notifications_enabled.setter
    def notifications_enabled(self, value):
        self._set_flag("notifications_enabled", value)

    @property
    def notif_budget(self):
        return self._flag("notif_budget")

    @notif_budget.setter
    def notif_budget(self, value):
        self._set_flag("notif_budget", value)

    @property
    def notif_debt(self):
        return self._flag("notif_debt")

    @notif_debt.setter
    def notif_debt(self, value):
        self._set_flag("notif_debt", value)

    @property
    def notif_savings(self):
        return self._flag("notif_savings")

    @notif_savings.setter
    def notif_savings(self, value):
        self._set_flag("notif_savings", value)

    @property
    def notif_reminder(self):
        return self._flag("notif_reminder")

    @notif_reminder.setter
    def notif_reminder(self, value):
        self._set_flag("notif_reminder", value)

    # --- sauvegarde --------------------------------------------------------
    @property
    def last_backup_at(self):
        return self.db.get_setting("last_backup_at", "") or ""

    @last_backup_at.setter
    def last_backup_at(self, value):
        self.db.set_setting("last_backup_at", value or "")

    def as_dict(self):
        return {
            "currency": self.currency,
            "theme": self.theme,
            "masked": self.masked,
            "onboarding_done": self.onboarding_done,
            "has_pin": self.has_pin,
            "auto_lock_minutes": self.auto_lock_minutes,
            "notifications_enabled": self.notifications_enabled,
            "notif_budget": self.notif_budget,
            "notif_debt": self.notif_debt,
            "notif_savings": self.notif_savings,
            "notif_reminder": self.notif_reminder,
        }
