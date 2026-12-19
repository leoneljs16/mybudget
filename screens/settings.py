"""Écran Réglages et écran de configuration du code PIN."""

import os
from datetime import date

from kivy.metrics import dp
from kivy.uix.widget import Widget

from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.card import MDCard

from components.cards import empty_state, info_banner, section_header
from components.inputs import (
    SelectorField,
    field_label,
    segment_control,
    text_field,
)
from components.theme import hex_rgba, palette
from components.ui import (
    icon,
    icon_badge,
    icon_button,
    label,
    primary_button,
    secondary_button,
)
from config import APP_NAME, APP_TAGLINE, APP_VERSION
from screens.base import BaseScreen, month_navigator, nav_row, switch_row
from utils.dates import add_months, now_iso, today
from utils.money import CURRENCIES, CURRENCY_CODES
from utils.platform_utils import is_android, share_file
from utils.security import hash_pin, is_valid_pin_format, verify_pin

AUTO_LOCK_OPTIONS = [
    ("0", "Jamais"),
    ("1", "Après 1 minute"),
    ("2", "Après 2 minutes"),
    ("5", "Après 5 minutes"),
    ("10", "Après 10 minutes"),
    ("15", "Après 15 minutes"),
    ("-1", "À la mise en arrière-plan"),
]


class SettingsScreen(BaseScreen):
    name = "settings"

    def __init__(self, app, **kwargs):
        super().__init__(app, **kwargs)
        ref = today()
        self._year, self._month = ref.year, ref.month

    def build_ui(self):
        app = self.app
        pal = palette(app)
        settings = app.settings
        root = MDBoxLayout(orientation="vertical", md_bg_color=pal["bg"])
        root.add_widget(self.make_toolbar("Réglages", back=True))
        scroll, body = self.scroll_body(pad_top=dp(2))
        root.add_widget(scroll)

        # ---------------------------------------------------------- Apparence
        body.add_widget(section_header(app, "Apparence et devise",
                                       icon_name="eye"))
        currency_options = [
            (code, f"{CURRENCIES[code]['name']} ({CURRENCIES[code]['symbol']})", None)
            for code in CURRENCY_CODES
        ]
        body.add_widget(SelectorField(
            app, "Devise", currency_options,
            selected=settings.currency, on_change=self._on_currency,
        ))
        body.add_widget(field_label(app, "Thème"))
        body.add_widget(segment_control(
            app,
            [("light", "Clair", None), ("dark", "Sombre", None)],
            settings.theme, self._on_theme,
        ))
        body.add_widget(switch_row(
            app, "Masquer les montants",
            "Remplace les montants par des points sur tous les écrans",
            active=settings.masked, on_change=self._on_masked, height=58,
        ))

        # ---------------------------------------------------------- Sécurité
        body.add_widget(section_header(app, "Sécurité", icon_name="shield-lock"))
        body.add_widget(nav_row(
            app, "shield-lock", "Code PIN",
            "Déverrouillage à l'ouverture de l'application"
            if settings.has_pin else "Aucun code PIN défini",
            "emerald", lambda: app.go("pin_setup"),
            trailing="Activé" if settings.has_pin else "Désactivé",
        ))
        auto_value = str(settings.auto_lock_minutes)
        auto_options = list(AUTO_LOCK_OPTIONS)
        if auto_value not in [opt[0] for opt in auto_options]:
            auto_options.append((auto_value, f"Après {auto_value} minutes"))
        body.add_widget(SelectorField(
            app, "Verrouillage automatique", auto_options,
            selected=auto_value, on_change=self._on_auto_lock,
        ))
        if settings.has_pin:
            lock_btn = secondary_button(
                app, "Verrouiller maintenant", app.lock_now, color=pal["blue"],
            )
            lock_btn.size_hint = (1, None)
            lock_btn.height = dp(42)
            body.add_widget(lock_btn)

        # ------------------------------------------------------- Notifications
        body.add_widget(section_header(app, "Notifications", icon_name="bell"))
        body.add_widget(switch_row(
            app, "Notifications",
            "Alertes de budget, échéances, objectifs et rappel",
            active=settings.notifications_enabled,
            on_change=self._on_notifications, height=58,
        ))
        if settings.notifications_enabled:
            body.add_widget(switch_row(
                app, "Alertes de budget",
                "Prévenir à 70 %, 90 % et 100 % du plafond",
                active=settings.notif_budget,
                on_change=lambda v: setattr(settings, "notif_budget", v),
                height=54,
            ))
            body.add_widget(switch_row(
                app, "Échéances de dettes",
                "Rappel quelques jours avant une échéance",
                active=settings.notif_debt,
                on_change=lambda v: setattr(settings, "notif_debt", v),
                height=54,
            ))
            body.add_widget(switch_row(
                app, "Objectifs atteints",
                "Féliciter quand un objectif d'épargne est atteint",
                active=settings.notif_savings,
                on_change=lambda v: setattr(settings, "notif_savings", v),
                height=54,
            ))
            body.add_widget(switch_row(
                app, "Rappel quotidien",
                "Inviter à saisir les opérations après 18 h",
                active=settings.notif_reminder,
                on_change=lambda v: setattr(settings, "notif_reminder", v),
                height=54,
            ))

        # ---------------------------------------------------- Sauvegardes
        body.add_widget(section_header(
            app, "Sauvegarde et restauration", icon_name="backup-restore",
        ))
        body.add_widget(primary_button(
            app, "Créer une sauvegarde maintenant", self._create_backup,
            height=46,
        ))
        import_btn = secondary_button(
            app, "Importer une sauvegarde (JSON)", self._import_backup,
            color=pal["blue"],
        )
        import_btn.size_hint = (1, None)
        import_btn.height = dp(42)
        body.add_widget(import_btn)
        if settings.last_backup_at:
            body.add_widget(label(
                app, "Dernière sauvegarde : " + settings.last_backup_at.replace("T", " "),
                size=10, color=pal["muted"], halign="center", adaptive=False,
                size_hint_y=None, height=dp(18), valign="middle", max_chars=46,
            ))
        body.add_widget(label(
            app,
            "Les sauvegardes sont des fichiers JSON complets (transactions, "
            "budgets, épargne, dettes, récurrences). Conservez-les en lieu sûr.",
            size=10, color=pal["muted"], adaptive=True,
        ))
        backups = app.backup.list_backups()
        if backups:
            body.add_widget(section_header(
                app, f"Sauvegardes locales ({len(backups)})",
            ))
            for item in backups:
                body.add_widget(self._backup_row(item, pal))
        else:
            body.add_widget(info_banner(
                app, "Aucune sauvegarde locale pour le moment.",
                tone="blue", icon_name="information",
            ))

        # ------------------------------------------------------------ Exports
        body.add_widget(section_header(app, "Exports CSV et PDF",
                                       icon_name="download"))
        body.add_widget(month_navigator(
            app, self._year, self._month, self._prev_month, self._next_month,
            on_today=self._today,
        ))
        row_month = MDBoxLayout(size_hint_y=None, height=dp(46), spacing=dp(8))
        csv_btn = primary_button(
            app, "CSV du mois", self._export_month_csv,
            color=pal["blue"], height=44,
        )
        csv_btn.size_hint_x = 1
        row_month.add_widget(csv_btn)
        pdf_btn = primary_button(
            app, "PDF du mois", self._export_month_pdf,
            color=pal["emerald"], height=44,
        )
        pdf_btn.size_hint_x = 1
        row_month.add_widget(pdf_btn)
        body.add_widget(row_month)
        row_year = MDBoxLayout(size_hint_y=None, height=dp(46), spacing=dp(8))
        csv_y = primary_button(
            app, f"CSV {self._year}", self._export_year_csv,
            color=pal["blue"], height=44,
        )
        csv_y.size_hint_x = 1
        row_year.add_widget(csv_y)
        pdf_y = primary_button(
            app, f"PDF {self._year}", self._export_year_pdf,
            color=pal["emerald"], height=44,
        )
        pdf_y.size_hint_x = 1
        row_year.add_widget(pdf_y)
        body.add_widget(row_year)
        body.add_widget(label(
            app,
            "Sur Android, le fichier est publié dans Téléchargements puis "
            "proposé au partage. Sur ordinateur, il est enregistré dans le "
            "dossier d'exports.",
            size=10, color=pal["muted"], adaptive=True,
        ))

        # ------------------------------------------------------------ Données
        body.add_widget(section_header(app, "Zone sensible",
                                       icon_name="trash-can-outline"))
        reset_btn = secondary_button(
            app, "Réinitialiser toutes les données", self._reset_confirm,
            color=pal["red"],
        )
        reset_btn.size_hint = (1, None)
        reset_btn.height = dp(44)
        body.add_widget(reset_btn)
        body.add_widget(label(
            app, "Transactions, budgets, épargne, dettes et récurrences seront "
                 "effacés. Catégories par défaut recréées ; réglages conservés.",
            size=10, color=pal["muted"], adaptive=True,
        ))

        # ---------------------------------------------------------- À propos
        body.add_widget(section_header(app, "À propos",
                                       icon_name="information"))
        about = MDCard(
            orientation="vertical",
            size_hint_y=None,
            height=dp(112),
            padding=[dp(16), dp(12), dp(16), dp(12)],
            spacing=dp(4),
            radius=[dp(18)] * 4,
            md_bg_color=pal["surface"],
            elevation=0,
            ripple_behavior=False,
        )
        about.add_widget(label(
            app, f"{APP_NAME} {APP_VERSION}", size=14, bold=True,
            color=pal["text"], adaptive=False, size_hint_y=None,
            height=dp(22), valign="middle",
        ))
        about.add_widget(label(
            app, APP_TAGLINE, size=11, color=pal["emerald"], bold=True,
            adaptive=False, size_hint_y=None, height=dp(18), valign="middle",
        ))
        about.add_widget(label(
            app,
            "100 % hors ligne : vos données restent sur votre appareil. "
            "Aucun compte, aucun serveur, aucune publicité.",
            size=10.5, color=pal["muted"], adaptive=True,
        ))
        body.add_widget(about)
        self.set_root(root)

    def _backup_row(self, item, pal):
        app = self.app
        row = MDCard(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(64),
            padding=[dp(10), dp(8), dp(4), dp(8)],
            spacing=dp(8),
            radius=[dp(16)] * 4,
            md_bg_color=pal["surface"],
            elevation=0,
            ripple_behavior=False,
        )
        row.add_widget(icon_badge(
            "file-document", pal["blue"],
            hex_rgba(pal["blue"], 0.24 if pal["is_dark"] else 0.14), size=34,
        ))
        middle = MDBoxLayout(orientation="vertical", size_hint_x=1, spacing=dp(1))
        middle.add_widget(label(
            app, item["filename"], size=10.5, bold=True, color=pal["text"],
            adaptive=False, size_hint_y=None, height=dp(17), valign="middle",
            max_chars=30,
        ))
        size_ko = max(item["size"] / 1024.0, 0.1)
        middle.add_widget(label(
            app, f"{item['modified']} · {size_ko:.1f} Ko".replace(".", ","),
            size=9.5, color=pal["muted"], adaptive=False, size_hint_y=None,
            height=dp(15), valign="middle", max_chars=38,
        ))
        row.add_widget(middle)
        row.add_widget(icon_button(
            "backup-restore",
            (lambda i=item: self._restore_confirm(i)),
            pal["emerald"], size=19, width=dp(34),
        ))
        row.add_widget(icon_button(
            "share-variant",
            (lambda i=item: self._share_backup(i)),
            pal["blue"], size=19, width=dp(34),
        ))
        row.add_widget(icon_button(
            "trash-can-outline",
            (lambda i=item: self._delete_backup_confirm(i)),
            pal["red"], size=19, width=dp(34),
        ))
        return row

    # ------------------------------------------------------------------
    def _on_currency(self, code):
        if code == self.app.settings.currency:
            return
        self.app.settings.currency = code
        self.snack("Devise mise à jour.")
        self.schedule(self.refresh, 0.05)

    def _on_theme(self, value):
        if value == self.app.settings.theme:
            return
        self.app.settings.theme = value
        self.app.apply_theme()
        self.snack("Thème mis à jour.")

    def _on_masked(self, value):
        self.app.settings.masked = bool(value)
        self.schedule(self.refresh, 0.05)

    def _on_auto_lock(self, value):
        try:
            self.app.settings.auto_lock_minutes = int(value)
        except (TypeError, ValueError):
            return
        labels = dict(AUTO_LOCK_OPTIONS)
        self.snack("Verrouillage automatique : "
                   + labels.get(str(value), f"{value} min").lower())

    def _on_notifications(self, value):
        self.app.settings.notifications_enabled = bool(value)
        if value:
            try:
                self.app.notifications.request_permission()
            except Exception:
                pass
        self.schedule(self.refresh, 0.05)

    # -------------------------- Sauvegardes
    def _create_backup(self):
        try:
            path = self.app.backup.create_backup()
        except Exception as exc:
            self.snack(f"Sauvegarde impossible : {exc}")
            return
        self.app.settings.last_backup_at = now_iso()
        self.snack("Sauvegarde créée : " + os.path.basename(path))
        self.schedule(self.refresh, 0.1)

    def _import_backup(self):
        self.app.go("backup_import")

    def _restore_confirm(self, item):
        self.app.dialogs.confirm(
            "Restaurer la sauvegarde",
            f"Toutes les données actuelles seront remplacées par le contenu de "
            f"« {item['filename']} ». Cette action est irréversible.",
            lambda i=item: self._do_restore(i),
            confirm_text="Restaurer", destructive=True,
        )

    def _do_restore(self, item):
        ok = self.app.restore_backup_from(item["path"])
        if ok:
            self.app.settings.last_backup_at = now_iso()

    def _share_backup(self, item):
        shared = False
        try:
            shared = share_file(item["path"], mime="application/json",
                               title="Partager la sauvegarde")
        except Exception:
            shared = False
        if shared:
            self.snack("Sauvegarde partagée.")
        else:
            self.snack("Partage disponible uniquement sur Android "
                       f"(fichier : {item['path']})", duration=3.2)

    def _delete_backup_confirm(self, item):
        self.app.dialogs.confirm(
            "Supprimer la sauvegarde",
            f"Le fichier « {item['filename']} » sera définitivement supprimé.",
            lambda i=item: self._do_delete_backup(i),
            confirm_text="Supprimer", destructive=True,
        )

    def _do_delete_backup(self, item):
        try:
            self.app.backup.delete_backup(item["path"])
        except ValueError as exc:
            self.snack(str(exc))
            return
        self.snack("Sauvegarde supprimée.")
        self.refresh()

    # -------------------------- Exports
    def _prev_month(self):
        prev = add_months(date(self._year, self._month, 1), -1)
        self._year, self._month = prev.year, prev.month
        self.refresh()

    def _next_month(self):
        nxt = add_months(date(self._year, self._month, 1), 1)
        self._year, self._month = nxt.year, nxt.month
        self.refresh()

    def _today(self):
        ref = today()
        self._year, self._month = ref.year, ref.month
        self.refresh()

    def _export_month_csv(self):
        self._run_export(
            lambda: self.app.exporter.export_month_csv(self._year, self._month),
            "text/csv",
        )

    def _export_month_pdf(self):
        self._run_export(
            lambda: self.app.exporter.export_month_pdf(self._year, self._month),
            "application/pdf",
        )

    def _export_year_csv(self):
        self._run_export(
            lambda: self.app.exporter.export_year_csv(self._year),
            "text/csv",
        )

    def _export_year_pdf(self):
        self._run_export(
            lambda: self.app.exporter.export_year_pdf(self._year),
            "application/pdf",
        )

    def _run_export(self, callback, mime):
        try:
            path = callback()
        except Exception as exc:
            self.snack(f"Export impossible : {exc}")
            return
        filename = os.path.basename(path)
        shared = False
        try:
            shared = share_file(path, mime=mime, title="Exporter MyBudget")
        except Exception:
            shared = False
        if shared:
            self.snack("Export partagé : " + filename)
        elif is_android():
            self.snack("Export enregistré : " + filename)
        else:
            self.app.dialogs.info(
                "Export terminé", f"Fichier créé :\n{path}",
            )

    # -------------------------- Réinitialisation
    def _reset_confirm(self):
        self.app.dialogs.confirm(
            "Réinitialiser les données",
            "Toutes vos transactions, budgets, objectifs d'épargne, dettes et "
            "récurrences seront définitivement supprimés. Les catégories par "
            "défaut seront recréées. Vos réglages (devise, thème, PIN, "
            "notifications) sont conservés.",
            self._do_reset, confirm_text="Réinitialiser", destructive=True,
        )

    def _do_reset(self):
        try:
            self.app.db.reset_all_data(keep_settings=True)
        except Exception as exc:
            self.snack(f"Réinitialisation impossible : {exc}")
            return
        self.app.on_data_restored()
        self.snack("Données réinitialisées.")


class PinSetupScreen(BaseScreen):
    name = "pin_setup"

    def __init__(self, app, **kwargs):
        super().__init__(app, **kwargs)
        self._current_field = None
        self._new_field = None
        self._confirm_field = None

    def build_ui(self):
        app = self.app
        pal = palette(app)
        settings = app.settings
        root = MDBoxLayout(orientation="vertical", md_bg_color=pal["bg"])
        root.add_widget(self.make_toolbar("Code PIN", back=True))
        scroll, body = self.scroll_body(pad_top=dp(6))
        root.add_widget(scroll)

        body.add_widget(info_banner(
            app,
            "Le code PIN (4 à 6 chiffres) verrouille l'application à son "
            "ouverture. Il est stocké de façon sécurisée (hachage PBKDF2) et "
            "n'est jamais transmis.",
            tone="blue", icon_name="shield-lock",
        ))
        if settings.has_pin:
            self._current_field = text_field(
                app, "Code PIN actuel", password=True, input_filter="int",
                max_text_length=6,
            )
            body.add_widget(self._current_field)

        body.add_widget(label(
            app,
            "Définir un nouveau code PIN" if not settings.has_pin
            else "Changer le code PIN",
            size=13, bold=True, color=pal["text"], adaptive=False,
            size_hint_y=None, height=dp(24), valign="middle",
        ))
        self._new_field = text_field(
            app, "Nouveau code PIN (4 à 6 chiffres)", password=True,
            input_filter="int", max_text_length=6,
        )
        body.add_widget(self._new_field)
        self._confirm_field = text_field(
            app, "Confirmer le nouveau code PIN", password=True,
            input_filter="int", max_text_length=6,
        )
        body.add_widget(self._confirm_field)
        body.add_widget(primary_button(
            app,
            "Enregistrer le code PIN" if not settings.has_pin
            else "Modifier le code PIN",
            self._save, height=48,
        ))

        if settings.has_pin:
            disable_btn = secondary_button(
                app, "Désactiver le code PIN", self._disable_confirm,
                color=pal["red"],
            )
            disable_btn.size_hint = (1, None)
            disable_btn.height = dp(44)
            body.add_widget(disable_btn)
            body.add_widget(label(
                app,
                "Pour désactiver le PIN, saisissez d'abord votre code actuel "
                "ci-dessus.",
                size=10, color=pal["muted"], adaptive=True,
            ))
        self.set_root(root)

    def _verify_current(self):
        settings = self.app.settings
        if not settings.has_pin:
            return True
        entered = (self._current_field.text or "").strip() if self._current_field else ""
        if not entered:
            self.snack("Saisissez votre code PIN actuel.")
            return False
        if not verify_pin(entered, settings.pin_hash):
            self.snack("Code PIN actuel incorrect.")
            return False
        return True

    def _save(self):
        app = self.app
        if not self._verify_current():
            return
        new_pin = (self._new_field.text or "").strip()
        confirm = (self._confirm_field.text or "").strip()
        if not is_valid_pin_format(new_pin):
            self.snack("Le code PIN doit contenir 4 à 6 chiffres.")
            return
        if new_pin != confirm:
            self.snack("Les deux codes PIN ne correspondent pas.")
            return
        try:
            app.settings.pin_hash = hash_pin(new_pin)
        except ValueError as exc:
            self.snack(str(exc))
            return
        self.snack("Code PIN enregistré.")
        app.back()

    def _disable_confirm(self):
        if not self._verify_current():
            return
        self.app.dialogs.confirm(
            "Désactiver le code PIN",
            "L'application ne demandera plus de code à l'ouverture.",
            self._do_disable, confirm_text="Désactiver", destructive=True,
        )

    def _do_disable(self):
        self.app.settings.pin_hash = ""
        self.app.settings.auto_lock_minutes = 0
        self.snack("Code PIN désactivé.")
        self.app.back()
