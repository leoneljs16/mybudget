"""Point d'entrée MyBudget : application KivyMD et navigation."""

import os
import time

from kivy.clock import Clock
from kivy.core.window import Window
from kivy.metrics import dp, sp
from kivy.uix.screenmanager import NoTransition

from kivymd.app import MDApp
from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.label import MDLabel
from kivymd.uix.screen import MDScreen
from kivymd.uix.screenmanager import MDScreenManager
from kivymd.uix.snackbar import MDSnackbar

from components.dialogs import Dialogs
from components.navigation import BottomNav, TABS
from components.theme import hex_rgba, palette
from config import APP_NAME, DB_FILENAME
from database.db_manager import DatabaseManager
from screens.backup_import import BackupImportScreen
from screens.budgets import BudgetsScreen
from screens.calendar import CalendarScreen
from screens.dashboard import DashboardScreen
from screens.debts import (
    DebtDetailScreen,
    DebtFormScreen,
    DebtPaymentFormScreen,
    DebtsScreen,
)
from screens.expenses import ExpensesScreen
from screens.forms import BudgetFormScreen, TransactionFormScreen
from screens.income import IncomeScreen
from screens.lock import LockScreen
from screens.more import MoreScreen
from screens.onboarding import OnboardingScreen
from screens.recurring import RecurringFormScreen, RecurringScreen
from screens.savings import (
    GoalFormScreen,
    SavingsDetailScreen,
    SavingsScreen,
    SavingsTxnFormScreen,
)
from screens.settings import PinSetupScreen, SettingsScreen
from screens.statistics import StatisticsScreen
from screens.transactions import TransactionsScreen
from services.backup_service import BackupService
from services.export_service import ExportService
from services.finance_service import FinanceService
from services.notification_service import NotificationService
from services.recurring_service import RecurringService
from services.settings_service import SettingsService
from utils.dates import now_iso, today
from utils.money import format_amount
from utils.platform_utils import is_android

TAB_NAMES = [tab[0] for tab in TABS]

SCREEN_CLASSES = [
    DashboardScreen,
    TransactionsScreen,
    BudgetsScreen,
    SavingsScreen,
    MoreScreen,
    IncomeScreen,
    ExpensesScreen,
    DebtsScreen,
    StatisticsScreen,
    CalendarScreen,
    RecurringScreen,
    SettingsScreen,
    SavingsDetailScreen,
    GoalFormScreen,
    SavingsTxnFormScreen,
    DebtDetailScreen,
    DebtFormScreen,
    DebtPaymentFormScreen,
    TransactionFormScreen,
    BudgetFormScreen,
    RecurringFormScreen,
    PinSetupScreen,
    BackupImportScreen,
]


class MainShell(MDScreen):
    """Conteneur principal : pile d'écrans, barre de navigation, thème."""

    name = "main"

    def __init__(self, app, **kwargs):
        super().__init__(**kwargs)
        self.app = app
        self._root = None
        self.history = []
        self.active_tab = "dashboard"
        pal = palette(app)
        self.md_bg_color = pal["bg"]
        self.bind(size=self._sync_root, pos=self._sync_root)

        self.sm = MDScreenManager(transition=NoTransition())
        for cls in SCREEN_CLASSES:
            self.sm.add_widget(cls(app))
        self.divider = MDBoxLayout(
            size_hint_y=None, height=dp(1), md_bg_color=pal["border"],
        )
        self.nav = BottomNav(
            app, active=self.active_tab, on_tab=self.switch_tab,
        )
        self._box = MDBoxLayout(
            orientation="vertical", md_bg_color=pal["bg"], spacing=0, padding=0,
        )
        self._box.add_widget(self.sm)
        self._box.add_widget(self.divider)
        self._box.add_widget(self.nav)
        self._root = self._box
        self.add_widget(self._box)
        self._sync_root()

        self.history = ["dashboard"]
        self.sm.current = "dashboard"
        self._update_chrome()

    def _sync_root(self, *args):
        if self._root is not None:
            self._root.pos = self.pos
            self._root.size = self.size

    def _show(self, name):
        screen = self.sm.get_screen(name)
        changed = self.sm.current != name
        if changed:
            self.sm.current = name
        if not changed and hasattr(screen, "refresh"):
            screen.refresh()
        self._update_chrome()

    def _update_chrome(self):
        current = self.sm.current
        is_tab = current in TAB_NAMES
        if self.nav is not None:
            if is_tab:
                self.nav.height = dp(62)
                self.nav.opacity = 1.0
                self.nav.disabled = False
                self.nav.set_active(self.active_tab)
            else:
                self.nav.height = 0
                self.nav.opacity = 0.0
                self.nav.disabled = True
        if self.divider is not None:
            self.divider.height = dp(1) if is_tab else 0
            self.divider.opacity = 1.0 if is_tab else 0.0

    def current_screen(self):
        return self.sm.current_screen

    def refresh_current(self):
        screen = self.sm.current_screen
        if screen is not None and hasattr(screen, "refresh"):
            screen.refresh()

    def switch_tab(self, name):
        if name not in TAB_NAMES:
            name = "dashboard"
        self.active_tab = name
        self.history = [name]
        self._show(name)

    def push(self, name, **params):
        screen = self.sm.get_screen(name)
        if hasattr(screen, "load"):
            screen.load(**params)
        self.history.append(name)
        self._show(name)

    def go(self, name, **params):
        if name in TAB_NAMES:
            self.switch_tab(name)
            return
        self.push(name, **params)

    def back(self):
        if len(self.history) > 1:
            self.history.pop()
            self._show(self.history[-1])
            return
        if self.sm.current != self.active_tab:
            self.switch_tab(self.active_tab)

    def reset_to(self, name):
        if name not in [cls.name for cls in SCREEN_CLASSES]:
            name = self.active_tab
        if name in TAB_NAMES:
            self.active_tab = name
        self.history = [name]
        self._show(name)

    def return_to(self, name):
        if name in self.history:
            while self.history and self.history[-1] != name:
                self.history.pop()
            if not self.history:
                self.history = [name]
            self._show(name)
            return
        if name in TAB_NAMES:
            self.switch_tab(name)
        else:
            self.back()

    def apply_theme(self):
        pal = palette(self.app)
        self.md_bg_color = pal["bg"]
        if self._root is not None:
            self._root.md_bg_color = pal["bg"]
        if self.divider is not None:
            self.divider.md_bg_color = pal["border"]
        if self.nav is not None:
            self.nav.apply_theme()
        self.refresh_current()


class AppRoot(MDScreen):
    """Racine : onboarding, verrouillage et application principale."""

    def __init__(self, app, **kwargs):
        super().__init__(**kwargs)
        self.app = app
        pal = palette(app)
        self.md_bg_color = pal["bg"]
        self.bind(size=self._sync_sm, pos=self._sync_sm)
        self.sm = MDScreenManager(transition=NoTransition())
        self.sm.size_hint = (None, None)
        self.onboarding = OnboardingScreen(app)
        self.lock = LockScreen(app)
        self.main = MainShell(app)
        self.sm.add_widget(self.onboarding)
        self.sm.add_widget(self.lock)
        self.sm.add_widget(self.main)
        self.add_widget(self.sm)
        self._sync_sm()

        if not app.settings.onboarding_done:
            self.sm.current = "onboarding"
        elif app.settings.has_pin:
            self.sm.current = "lock"
        else:
            self.sm.current = "main"
        self._sync_sm()

    def _sync_sm(self, *args):
        if self.sm is not None:
            self.sm.pos = self.pos
            self.sm.size = self.size


class MyBudgetApp(MDApp):
    def _resolve_data_dir(self):
        if is_android():
            try:
                from android.storage import app_storage_path
                path = app_storage_path()
                if path:
                    return path
            except Exception:
                pass
        return os.path.join(os.path.expanduser("~"), ".mybudget")

    def build(self):
        self.title = APP_NAME
        self.theme_cls.material_style = "M2"
        self.theme_cls.primary_palette = "Teal"

        data_dir = self._resolve_data_dir()
        os.makedirs(data_dir, exist_ok=True)
        db_path = os.path.join(data_dir, DB_FILENAME)
        self.db = DatabaseManager(db_path)
        self.settings = SettingsService(self.db)
        self.finance = FinanceService(self.db)
        self.recurring = RecurringService(self.db)
        self.notifications = NotificationService(
            self.db, self.finance, self.settings,
        )
        self.exporter = ExportService(
            self.db, self.finance, os.path.join(data_dir, "exports"),
        )
        self.backup = BackupService(self.db, os.path.join(data_dir, "backups"))
        self.dialogs = Dialogs(self)

        self.theme_cls.theme_style = (
            "Dark" if self.settings.theme == "dark" else "Light"
        )
        pal = palette(self)
        Window.clearcolor = hex_rgba(pal["bg"])
        try:
            Window.softinput_mode = "below_target"
        except Exception:
            pass
        if not is_android():
            try:
                Window.size = (412, 860)
            except Exception:
                pass

        self._last_active = time.monotonic()
        self._paused_at = None
        self._auto_lock_event = None
        self._startup_event = None

        self.root = AppRoot(self)
        Window.bind(on_keyboard=self._on_keyboard, on_touch_down=self._on_touch)
        self._auto_lock_event = Clock.schedule_interval(
            self._auto_lock_tick, 15,
        )
        self._startup_event = Clock.schedule_once(self._startup_tasks, 0.6)
        return self.root

    # ------------------------------------------------------------------
    # Formatage et raccourcis
    # ------------------------------------------------------------------
    def fmt(self, minor, show_sign=False):
        return format_amount(
            int(minor or 0), self.settings.currency,
            masked=self.settings.masked, with_symbol=True,
            show_sign=show_sign,
        )

    def input_amount_text(self, minor):
        return format_amount(
            int(minor or 0), self.settings.currency,
            masked=False, with_symbol=False,
        )

    def snack(self, text, duration=2.4):
        bar = MDSnackbar(
            duration=duration,
            size_hint_x=0.92,
            y=dp(78),
            padding=[dp(16), dp(10), dp(16), dp(10)],
            radius=[dp(12)] * 4,
            md_bg_color="#12264D",
        )
        bar.add_widget(MDLabel(
            text=str(text),
            font_size=sp(12.5),
            theme_text_color="Custom",
            text_color="#FFFFFF",
            halign="left",
            valign="middle",
            adaptive_height=True,
        ))
        bar.open()
        return bar

    # ------------------------------------------------------------------
    # Navigation
    # ------------------------------------------------------------------
    def go(self, name, **params):
        if self.root is None or self.root.sm.current != "main":
            return
        self.root.main.go(name, **params)

    def back(self):
        if self.root is not None and self.root.sm.current == "main":
            self.root.main.back()

    def switch_tab(self, name):
        if self.root is None or self.root.sm.current != "main":
            self.root.sm.current = "main"
            self.root.main._update_chrome()
        self.root.main.switch_tab(name)

    def return_to(self, name):
        if self.root is not None and self.root.sm.current == "main":
            self.root.main.return_to(name)

    def open_transaction_form(self, tx_type="expense", txn_id=None):
        self.go("transaction_form", tx_type=tx_type, txn_id=txn_id)

    # ------------------------------------------------------------------
    # Cycle de vie / sécurité
    # ------------------------------------------------------------------
    def finish_onboarding(self):
        self.settings.onboarding_done = True
        self._last_active = time.monotonic()
        if self.settings.has_pin:
            self.root.sm.current = "lock"
        else:
            self.enter_main()

    def enter_main(self):
        self.root.sm.current = "main"
        self.root.main.active_tab = "dashboard"
        self.root.main.reset_to("dashboard")
        self._last_active = time.monotonic()
        self._run_housekeeping()

    def unlock_success(self):
        self.root.sm.current = "main"
        self.root.main._update_chrome()
        self.root.main.refresh_current()
        self._last_active = time.monotonic()
        self._run_housekeeping()

    def lock_now(self):
        if not self.settings.has_pin:
            return
        if self.root is None or self.root.sm.current != "main":
            return
        self.dialogs.close()
        self.root.sm.current = "lock"

    def toggle_mask(self):
        self.settings.masked = not self.settings.masked
        self.snack(
            "Montants masqués." if self.settings.masked
            else "Montants affichés."
        )
        if self.root is not None and self.root.sm.current == "main":
            Clock.schedule_once(lambda dt: self.root.main.refresh_current(), 0.05)

    def apply_theme(self):
        self.theme_cls.theme_style = (
            "Dark" if self.settings.theme == "dark" else "Light"
        )
        pal = palette(self)
        Window.clearcolor = hex_rgba(pal["bg"])
        if self.root is not None:
            self.root.md_bg_color = pal["bg"]
            self.root.main.apply_theme()

    # ------------------------------------------------------------------
    # Données, sauvegarde
    # ------------------------------------------------------------------
    def on_data_restored(self):
        try:
            self.recurring.process_due()
        except Exception:
            pass
        if self.root is not None and self.root.sm.current == "main":
            self.root.main.refresh_current()

    def restore_backup_from(self, path):
        try:
            self.backup.restore_backup(path)
        except ValueError as exc:
            self.dialogs.info("Restauration impossible", str(exc))
            return False
        except Exception as exc:
            self.dialogs.info(
                "Restauration impossible",
                f"Le fichier n'a pas pu être restauré : {exc}",
            )
            return False
        self.settings.last_backup_at = now_iso()
        self.on_data_restored()
        if self.root is not None and self.root.sm.current == "main":
            self.root.main.active_tab = "dashboard"
            self.root.main.reset_to("dashboard")
        self.snack("Sauvegarde restaurée.")
        return True

    # ------------------------------------------------------------------
    # Tâches de fond
    # ------------------------------------------------------------------
    def _run_housekeeping(self):
        try:
            self.recurring.process_due(today().isoformat())
        except Exception:
            pass
        if self.settings.notifications_enabled:
            try:
                self.notifications.request_permission()
            except Exception:
                pass
            try:
                self.notifications.check_all(today().isoformat())
            except Exception:
                pass
        if self.root is not None and self.root.sm.current == "main":
            self.root.main.refresh_current()

    def _startup_tasks(self, dt=None):
        self._startup_event = None
        if not self.settings.onboarding_done:
            return
        if self.root is not None and self.root.sm.current == "main":
            self._run_housekeeping()

    def _on_touch(self, window, touch):
        self._last_active = time.monotonic()
        return False

    def _auto_lock_tick(self, dt=None):
        if self.root is None or self.root.sm.current != "main":
            return
        if not self.settings.has_pin:
            return
        minutes = self.settings.auto_lock_minutes
        if minutes <= 0:
            return
        if self.dialogs.current is not None:
            return
        idle_seconds = time.monotonic() - self._last_active
        if idle_seconds >= minutes * 60:
            self.lock_now()

    def _on_keyboard(self, window, key, scancode, codepoint, modifiers):
        if key != 27:
            return False
        if self.root is None:
            return False
        current = self.root.sm.current
        if current == "lock":
            return True
        if current == "main":
            if self.dialogs.current is not None:
                self.dialogs.close()
                return True
            shell = self.root.main
            if len(shell.history) > 1:
                shell.back()
                return True
            if shell.sm.current != shell.active_tab:
                shell.switch_tab(shell.active_tab)
                return True
            return False
        return True

    def on_pause(self):
        self._paused_at = time.monotonic()
        return True

    def on_resume(self):
        now = time.monotonic()
        if (
            self.settings.has_pin and self.root is not None
            and self.root.sm.current == "main"
        ):
            minutes = self.settings.auto_lock_minutes
            if minutes == -1:
                self.lock_now()
            elif minutes > 0:
                paused = self._paused_at or self._last_active
                if (now - paused) / 60.0 >= minutes:
                    self.lock_now()
        self._paused_at = None
        self._last_active = now
        if self.root is not None and self.root.sm.current == "main":
            Clock.schedule_once(lambda dt: self._run_housekeeping(), 0.3)

    def on_stop(self):
        try:
            if self._auto_lock_event is not None:
                Clock.unschedule(self._auto_lock_event)
            if self._startup_event is not None:
                Clock.unschedule(self._startup_event)
        except Exception:
            pass
        try:
            self.db.close()
        except Exception:
            pass


if __name__ == "__main__":
    MyBudgetApp().run()
