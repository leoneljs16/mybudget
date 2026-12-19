"""Écrans dettes et créances."""

from kivy.metrics import dp

from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.card import MDCard

from components.cards import (
    DEBT_STATE_META,
    debt_card,
    empty_state,
    info_banner,
    section_header,
    stat_tile,
)
from components.inputs import (
    DateField,
    amount_filter,
    segment_control,
    text_field,
)
from components.theme import hex_rgba, palette
from components.ui import (
    chip,
    icon,
    icon_badge,
    icon_button,
    label,
    primary_button,
    progress_bar,
    secondary_button,
)
from screens.base import BaseScreen
from utils.dates import add_days, date_label, today
from utils.money import CURRENCIES, parse_amount


def _state_color(pal, state):
    tint = DEBT_STATE_META.get(state, ("", "blue"))[1]
    return {
        "blue": pal["blue"], "amber": pal["amber"],
        "red": pal["red"], "emerald": pal["emerald"],
    }.get(tint, pal["blue"])


class DebtsScreen(BaseScreen):
    name = "debts"

    def __init__(self, app, **kwargs):
        super().__init__(app, **kwargs)
        self.direction_filter = "all"
        self._list_box = None
        self._count_label = None

    def load(self, direction=None):
        if direction in ("all", "payable", "receivable"):
            self.direction_filter = direction

    def build_ui(self):
        app = self.app
        pal = palette(app)
        self._list_box = None
        self._count_label = None
        root = MDBoxLayout(orientation="vertical", md_bg_color=pal["bg"])
        root.add_widget(self.make_toolbar(
            "Dettes et créances", back=True,
            actions=[("plus", lambda *a: app.go("debt_form"))],
        ))
        scroll, body = self.scroll_body(pad_top=dp(4))
        root.add_widget(scroll)

        payable = app.db.debt_totals("payable")
        receivable = app.db.debt_totals("receivable")
        tiles = MDBoxLayout(size_hint_y=None, height=dp(84), spacing=dp(8))
        tiles.add_widget(stat_tile(
            app, "À rembourser", app.fmt(payable.get("remaining_minor", 0)),
            "arrow-top-right", "amber", height=dp(84),
        ))
        tiles.add_widget(stat_tile(
            app, "À encaisser", app.fmt(receivable.get("remaining_minor", 0)),
            "arrow-bottom-left", "blue", height=dp(84),
        ))
        body.add_widget(tiles)

        all_overview = app.finance.debts_overview()
        if all_overview["overdue_count"]:
            body.add_widget(info_banner(
                app,
                f"{all_overview['overdue_count']} échéance(s) en retard. "
                "Pensez à régulariser ou à mettre à jour la date.",
                tone="amber", icon_name="alert-circle",
            ))

        body.add_widget(segment_control(
            app,
            [("all", "Toutes", None), ("payable", "À payer", None),
             ("receivable", "À recevoir", None)],
            self.direction_filter,
            self._on_filter_change,
        ))

        self._count_label = label(
            app, "", size=11.5, bold=True, color=pal["muted"],
            adaptive=False, size_hint_y=None, height=dp(20), valign="middle",
        )
        body.add_widget(self._count_label)
        self._list_box = MDBoxLayout(
            orientation="vertical", size_hint_y=None,
            adaptive_height=True, spacing=dp(8),
        )
        body.add_widget(self._list_box)
        self._refresh_list()
        self.set_root(root)

    def _on_filter_change(self, value):
        self.direction_filter = value
        self._refresh_list()

    def _refresh_list(self):
        if self._list_box is None:
            return
        app = self.app
        pal = palette(app)
        direction = None if self.direction_filter == "all" else self.direction_filter
        overview = app.finance.debts_overview(direction=direction)
        items = overview["items"]
        if self._count_label is not None:
            self._count_label.text = (
                f"{len(items)} élément(s) · {overview['open_count']} en cours"
            )
        self._list_box.clear_widgets()
        if not items:
            self._list_box.add_widget(empty_state(
                app, "hand-coin", "Aucune dette ou créance",
                "Suivez l'argent que vous devez ou que l'on vous doit, "
                "avec les échéances et remboursements.",
                action_text="Ajouter",
                on_action=lambda: app.go("debt_form"),
                height=dp(210),
            ))
            return
        for debt in items:
            self._list_box.add_widget(debt_card(
                app, debt,
                on_release=(lambda d=debt: app.go(
                    "debt_detail", debt_id=d["id"]
                )),
            ))


class DebtDetailScreen(BaseScreen):
    name = "debt_detail"

    def __init__(self, app, **kwargs):
        super().__init__(app, **kwargs)
        self.debt_id = None

    def load(self, debt_id=None):
        self.debt_id = debt_id

    def build_ui(self):
        app = self.app
        pal = palette(app)
        detail = app.finance.debt_detail(self.debt_id) if self.debt_id else None
        root = MDBoxLayout(orientation="vertical", md_bg_color=pal["bg"])
        if not detail:
            root.add_widget(self.make_toolbar("Dette", back=True))
            scroll, body = self.scroll_body()
            root.add_widget(scroll)
            body.add_widget(empty_state(
                app, "alert-circle", "Élément introuvable",
                "Cette dette a peut-être été supprimée.",
                action_text="Retour aux dettes",
                on_action=app.back, height=dp(220),
            ))
            self.set_root(root)
            return
        debt = detail["debt"]
        payments = detail["payments"]
        payable = debt["direction"] == "payable"
        title = "Dette" if payable else "Créance"
        root.add_widget(self.make_toolbar(title, back=True))
        scroll, body = self.scroll_body(pad_top=dp(4))
        root.add_widget(scroll)

        state = debt.get("state") or "open"
        state_text = DEBT_STATE_META.get(state, ("En cours", "blue"))[0]
        accent = _state_color(pal, state)
        dir_color = pal["amber"] if payable else pal["blue"]
        remaining = int(debt["remaining_minor"])
        paid = int(debt["paid_minor"])
        principal = int(debt["principal_minor"])
        progress = float(debt.get("progress", 0) or 0)

        hero = MDCard(
            orientation="vertical",
            adaptive_height=True,
            size_hint_y=None,
            padding=[dp(16), dp(14), dp(16), dp(14)],
            spacing=dp(6),
            radius=[dp(20)] * 4,
            md_bg_color=pal["surface"],
            elevation=0,
            ripple_behavior=False,
        )
        top = MDBoxLayout(size_hint_y=None, height=dp(38), spacing=dp(10))
        top.add_widget(icon_badge(
            "arrow-top-right" if payable else "arrow-bottom-left",
            dir_color, hex_rgba(dir_color, 0.24 if pal["is_dark"] else 0.14),
            size=38,
        ))
        top.add_widget(label(
            app, debt["counterparty"], size=14.5, bold=True, adaptive=False,
            size_hint=(1, 1), valign="middle",
        ))
        top.add_widget(chip(
            app, state_text, fg=accent,
            bg=hex_rgba(accent, 0.24 if pal["is_dark"] else 0.14), size=9.5,
        ))
        hero.add_widget(top)
        hero.add_widget(label(
            app, app.fmt(remaining), size=25, bold=True,
            color=pal["text"] if state != "settled" else pal["muted"],
            adaptive=False, size_hint_y=None, height=dp(36), valign="middle",
            max_chars=22,
        ))
        verb = "Remboursé" if payable else "Encaissé"
        hero.add_widget(label(
            app, f"{verb} : {app.fmt(paid)} sur {app.fmt(principal)}",
            size=10.5, color=pal["muted"], adaptive=False, size_hint_y=None,
            height=dp(16), valign="middle",
        ))
        hero.add_widget(progress_bar(app, min(progress, 100), color=accent, height=10))
        hero.add_widget(label(
            app, f"Échéance : {date_label(debt['due_date'])} · {progress:.0f} %",
            size=10.5, color=pal["muted"], adaptive=False, size_hint_y=None,
            height=dp(17), valign="middle",
        ))
        if debt.get("note"):
            hero.add_widget(label(
                app, debt["note"], size=11, color=pal["muted"],
            ))
        body.add_widget(hero)

        if state != "settled":
            label_text = ("Enregistrer un remboursement" if payable
                          else "Enregistrer un encaissement")
            body.add_widget(primary_button(
                app, label_text, self._add_payment, height=48,
            ))
        else:
            done_msg = ("Dette réglée." if payable else "Créance encaissée.")
            if remaining > 0:
                done_msg = ("Dette clôturée manuellement." if payable
                            else "Créance clôturée manuellement.")
            body.add_widget(info_banner(
                app, done_msg + " Aucun mouvement restant à suivre.",
                tone="emerald", icon_name="check-circle",
            ))

        manage = MDBoxLayout(size_hint_y=None, height=dp(42), spacing=dp(4))
        edit_btn = secondary_button(app, "Modifier", self._edit, color=pal["blue"])
        edit_btn.size_hint = (1, 1)
        manage.add_widget(edit_btn)
        del_btn = secondary_button(app, "Supprimer", self._delete_confirm,
                                   color=pal["red"])
        del_btn.size_hint = (1, 1)
        manage.add_widget(del_btn)
        body.add_widget(manage)

        if debt["status"] == "open" and remaining > 0:
            close_btn = secondary_button(
                app, "Marquer comme réglée" if payable else "Marquer comme encaissée",
                self._mark_settled_confirm, color=pal["muted"],
            )
            close_btn.size_hint = (1, None)
            close_btn.height = dp(40)
            body.add_widget(close_btn)
        elif debt["status"] == "settled" and remaining > 0:
            reopen_btn = secondary_button(
                app, "Rouvrir le suivi", self._reopen, color=pal["emerald"],
            )
            reopen_btn.size_hint = (1, None)
            reopen_btn.height = dp(40)
            body.add_widget(reopen_btn)

        section_title = "Remboursements" if payable else "Encaissements"
        body.add_widget(section_header(app, section_title))
        if not payments:
            body.add_widget(label(
                app,
                "Aucun remboursement enregistré." if payable
                else "Aucun encaissement enregistré.",
                size=11, color=pal["muted"], halign="center",
                adaptive=False, size_hint_y=None, height=dp(44),
                valign="middle",
            ))
        else:
            for payment in payments:
                body.add_widget(self._payment_row(payment, pal))
        self.set_root(root)

    def _payment_row(self, payment, pal):
        app = self.app
        row = MDCard(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(60),
            padding=[dp(10), dp(8), dp(6), dp(8)],
            spacing=dp(8),
            radius=[dp(16)] * 4,
            md_bg_color=pal["surface"],
            elevation=0,
            ripple_behavior=False,
        )
        row.add_widget(icon_badge(
            "cash", pal["emerald"],
            hex_rgba(pal["emerald"], 0.24 if pal["is_dark"] else 0.14), size=34,
        ))
        middle = MDBoxLayout(orientation="vertical", size_hint_x=1, spacing=dp(1))
        middle.add_widget(label(
            app, date_label(payment["date"]), size=12.5, bold=True,
            adaptive=False, size_hint_y=None, height=dp(18), valign="middle",
        ))
        middle.add_widget(label(
            app, payment.get("note") or "—", size=9.8, color=pal["muted"],
            adaptive=False, size_hint_y=None, height=dp(15), valign="middle",
            max_chars=34,
        ))
        row.add_widget(middle)
        row.add_widget(label(
            app, app.fmt(int(payment["amount_minor"])), size=12, bold=True,
            color=pal["emerald"], halign="right", adaptive=False,
            size_hint=(None, 1), width=dp(98), valign="middle", max_chars=14,
        ))
        row.add_widget(icon_button(
            "trash-can-outline",
            (lambda p=payment: self._delete_payment(p)),
            pal["muted"], size=18, width=dp(34),
        ))
        return row

    def _add_payment(self):
        self.app.go("debt_payment_form", debt_id=self.debt_id)

    def _edit(self):
        self.app.go("debt_form", debt_id=self.debt_id)

    def _delete_confirm(self):
        self.app.dialogs.confirm(
            "Supprimer", "Cet élément et tout son historique de remboursements "
            "seront définitivement supprimés.",
            self._do_delete, confirm_text="Supprimer", destructive=True,
        )

    def _do_delete(self):
        self.app.db.delete_debt(self.debt_id)
        self.snack("Élément supprimé.")
        self.app.back()

    def _mark_settled_confirm(self):
        debt = self.app.db.get_debt(self.debt_id)
        if not debt:
            return
        remaining = int(debt["remaining_minor"])
        text = "Le solde restant ne sera plus suivi."
        if remaining > 0:
            text = (f"Le solde restant de {self.app.fmt(remaining)} ne sera "
                    "plus suivi comme une dette ouverte. Vous pourrez rouvrir "
                    "le suivi si besoin.")
        self.app.dialogs.confirm(
            "Marquer comme réglée", text, self._mark_settled,
            confirm_text="Marquer réglée",
        )

    def _mark_settled(self):
        self.app.db.set_debt_status(self.debt_id, "settled")
        self.snack("Suivi clôturé.")
        self.refresh()

    def _reopen(self):
        self.app.db.set_debt_status(self.debt_id, "open")
        self.snack("Suivi rouvert.")
        self.refresh()

    def _delete_payment(self, payment):
        self.app.dialogs.confirm(
            "Supprimer le mouvement",
            "Ce remboursement sera retiré de l'historique et le solde restant "
            "recalculé.",
            lambda p=payment: self._do_delete_payment(p),
            confirm_text="Supprimer", destructive=True,
        )

    def _do_delete_payment(self, payment):
        try:
            self.app.db.delete_debt_payment(payment["id"])
        except ValueError as exc:
            self.snack(str(exc))
            return
        self.snack("Mouvement supprimé.")
        self.refresh()


class DebtFormScreen(BaseScreen):
    name = "debt_form"

    def __init__(self, app, **kwargs):
        super().__init__(app, **kwargs)
        self.debt_id = None
        self._debt = None
        self.direction = "payable"
        self._counterparty_field = None
        self._amount_field = None
        self._due_field = None
        self._note_field = None

    def load(self, debt_id=None):
        self.debt_id = debt_id

    def build_ui(self):
        app = self.app
        pal = palette(app)
        currency = app.settings.currency
        symbol = CURRENCIES.get(currency, CURRENCIES["MGA"])["symbol"]
        self._debt = app.db.get_debt(self.debt_id) if self.debt_id else None
        editing = self._debt is not None
        root = MDBoxLayout(orientation="vertical", md_bg_color=pal["bg"])
        root.add_widget(self.make_toolbar(
            "Modifier" if editing else "Nouvelle dette ou créance", back=True,
        ))
        if self.debt_id and not editing:
            scroll, body = self.scroll_body()
            root.add_widget(scroll)
            body.add_widget(empty_state(
                app, "alert-circle", "Élément introuvable",
                "Cet élément a peut-être été supprimé.",
                action_text="Retour", on_action=app.back, height=dp(210),
            ))
            self.set_root(root)
            return
        scroll, body = self.scroll_body(pad_top=dp(4))
        root.add_widget(scroll)

        self.direction = self._debt["direction"] if editing else "payable"
        body.add_widget(segment_control(
            app,
            [("payable", "Je dois", None), ("receivable", "On me doit", None)],
            self.direction, self._on_direction,
        ))
        self._counterparty_field = text_field(
            app, "Tiers (personne ou organisme)",
            text=(self._debt["counterparty"] if editing else ""),
            max_text_length=100,
        )
        body.add_widget(self._counterparty_field)
        self._amount_field = text_field(
            app, f"Montant initial ({symbol})",
            text=(app.input_amount_text(self._debt["principal_minor"]) if editing else ""),
            input_filter=amount_filter,
        )
        body.add_widget(self._amount_field)
        default_due = (
            self._debt["due_date"] if editing
            else add_days(today(), 30).isoformat()
        )
        self._due_field = DateField(app, "Date d'échéance", value=default_due)
        body.add_widget(self._due_field)
        self._note_field = text_field(
            app, "Note (optionnelle)",
            text=(self._debt.get("note") or "" if editing else ""),
            max_text_length=300,
        )
        body.add_widget(self._note_field)

        if editing and int(self._debt.get("paid_minor", 0)) > 0:
            body.add_widget(info_banner(
                app,
                f"{app.fmt(self._debt['paid_minor'])} déjà réglé. Le montant "
                "initial ne peut pas être inférieur à ce montant.",
                tone="blue", icon_name="information",
            ))

        body.add_widget(primary_button(
            app, "Enregistrer", self._save, height=48,
        ))
        if editing:
            delete_btn = secondary_button(
                app, "Supprimer", self._delete_confirm, color=pal["red"],
            )
            delete_btn.size_hint = (1, None)
            delete_btn.height = dp(44)
            body.add_widget(delete_btn)
        self.set_root(root)

    def _on_direction(self, value):
        self.direction = value

    def _save(self):
        app = self.app
        counterparty = (self._counterparty_field.text or "").strip()
        if not counterparty:
            self.snack("Le nom du tiers est obligatoire.")
            return
        try:
            principal = parse_amount(self._amount_field.text, app.settings.currency)
        except ValueError as exc:
            self.snack(str(exc))
            return
        due = self._due_field.value
        note = (self._note_field.text or "").strip()
        try:
            if self._debt is not None:
                app.db.update_debt(
                    self._debt["id"], direction=self.direction,
                    counterparty=counterparty, principal_minor=principal,
                    due_date=due, note=note,
                )
                updated = app.db.get_debt(self._debt["id"])
                if updated:
                    desired = "settled" if int(updated["remaining_minor"]) <= 0 else "open"
                    if updated["status"] != desired:
                        app.db.set_debt_status(updated["id"], desired)
                message = "Élément modifié."
            else:
                app.db.add_debt(
                    self.direction, counterparty, principal, due, note=note,
                )
                message = "Élément ajouté."
        except ValueError as exc:
            self.snack(str(exc))
            return
        self.snack(message)
        app.back()

    def _delete_confirm(self):
        if self._debt is None:
            return
        self.app.dialogs.confirm(
            "Supprimer", "Cet élément et tout son historique de remboursements "
            "seront définitivement supprimés.",
            self._do_delete, confirm_text="Supprimer", destructive=True,
        )

    def _do_delete(self):
        self.app.db.delete_debt(self._debt["id"])
        self.snack("Élément supprimé.")
        self.app.return_to("debts")


class DebtPaymentFormScreen(BaseScreen):
    name = "debt_payment_form"

    def __init__(self, app, **kwargs):
        super().__init__(app, **kwargs)
        self.debt_id = None
        self._debt = None
        self._amount_field = None
        self._date_field = None
        self._note_field = None

    def load(self, debt_id=None):
        self.debt_id = debt_id

    def build_ui(self):
        app = self.app
        pal = palette(app)
        currency = app.settings.currency
        symbol = CURRENCIES.get(currency, CURRENCIES["MGA"])["symbol"]
        self._debt = app.db.get_debt(self.debt_id) if self.debt_id else None
        payable = (self._debt or {}).get("direction", "payable") == "payable"
        title = "Remboursement" if payable else "Encaissement"
        root = MDBoxLayout(orientation="vertical", md_bg_color=pal["bg"])
        root.add_widget(self.make_toolbar(title, back=True))

        if not self._debt:
            scroll, body = self.scroll_body()
            root.add_widget(scroll)
            body.add_widget(empty_state(
                app, "alert-circle", "Élément introuvable",
                "Impossible d'enregistrer ce mouvement.",
                action_text="Retour", on_action=app.back, height=dp(210),
            ))
            self.set_root(root)
            return
        remaining = int(self._debt["remaining_minor"])
        if self._debt["status"] == "settled" or remaining <= 0:
            scroll, body = self.scroll_body()
            root.add_widget(scroll)
            body.add_widget(empty_state(
                app, "check-circle",
                "Déjà réglé" if payable else "Déjà encaissé",
                "Le solde restant est nul. Rouvrez le suivi depuis le détail "
                "si nécessaire.",
                action_text="Retour", on_action=app.back, height=dp(210),
            ))
            self.set_root(root)
            return

        scroll, body = self.scroll_body(pad_top=dp(4))
        root.add_widget(scroll)

        dir_color = pal["amber"] if payable else pal["blue"]
        head = MDCard(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(68),
            padding=[dp(12), dp(10), dp(12), dp(10)],
            spacing=dp(10),
            radius=[dp(16)] * 4,
            md_bg_color=pal["surface"],
            elevation=0,
            ripple_behavior=False,
        )
        head.add_widget(icon_badge(
            "arrow-top-right" if payable else "arrow-bottom-left",
            dir_color, hex_rgba(dir_color, 0.24 if pal["is_dark"] else 0.14),
            size=38,
        ))
        col = MDBoxLayout(orientation="vertical", size_hint_x=1, spacing=dp(1))
        col.add_widget(label(
            app, self._debt["counterparty"], size=13, bold=True,
            adaptive=False, size_hint_y=None, height=dp(19), valign="middle",
            max_chars=26,
        ))
        col.add_widget(label(
            app, "Solde restant : " + app.fmt(remaining), size=10.5,
            color=pal["muted"], adaptive=False, size_hint_y=None,
            height=dp(16), valign="middle", max_chars=36,
        ))
        head.add_widget(col)
        body.add_widget(head)

        self._amount_field = text_field(
            app, f"Montant ({symbol})",
            text=app.input_amount_text(remaining).replace(" ", ""),
            input_filter=amount_filter, height=64,
        )
        body.add_widget(self._amount_field)
        self._date_field = DateField(app, "Date", value=today().isoformat())
        body.add_widget(self._date_field)
        self._note_field = text_field(
            app, "Note (optionnelle)", max_text_length=300,
        )
        body.add_widget(self._note_field)
        body.add_widget(primary_button(
            app,
            "Enregistrer le remboursement" if payable else "Enregistrer l'encaissement",
            self._save, height=48,
        ))
        self.set_root(root)

    def _save(self):
        app = self.app
        try:
            amount = parse_amount(self._amount_field.text, app.settings.currency)
        except ValueError as exc:
            self.snack(str(exc))
            return
        note = (self._note_field.text or "").strip()
        try:
            app.db.add_debt_payment(
                self.debt_id, amount, self._date_field.value, note=note,
            )
        except ValueError as exc:
            self.snack(str(exc))
            return
        payable = self._debt["direction"] == "payable"
        self.snack("Remboursement enregistré." if payable else "Encaissement enregistré.")
        app.back()
