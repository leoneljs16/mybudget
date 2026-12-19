"""Formulaires transaction et budget."""

from datetime import date

from kivy.metrics import dp

from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.card import MDCard

from components.cards import empty_state, info_banner
from components.inputs import (
    DateField,
    SelectorField,
    amount_filter,
    field_label,
    segment_control,
    text_field,
)
from components.theme import palette
from components.ui import label, primary_button, secondary_button
from config import PAYMENT_METHODS
from screens.base import BaseScreen
from utils.dates import month_label, today
from utils.money import CURRENCIES, parse_amount


def _category_options(app, txn_type, selected_id=None):
    cats = app.db.list_categories(txn_type)
    options = [(c["id"], c["name"], c.get("icon")) for c in cats]
    if selected_id is not None and not any(opt[0] == selected_id for opt in options):
        selected_id = options[0][0] if options else None
    if selected_id is None and options:
        selected_id = options[0][0]
    return options, selected_id


class TransactionFormScreen(BaseScreen):
    name = "transaction_form"

    def __init__(self, app, **kwargs):
        super().__init__(app, **kwargs)
        self.tx_type = "expense"
        self.txn_id = None
        self._txn = None
        self._type = "expense"
        self._category_field = None
        self._amount_field = None
        self._date_field = None
        self._payment_field = None
        self._description_field = None
        self._note_field = None

    def load(self, tx_type="expense", txn_id=None):
        self.tx_type = tx_type if tx_type in ("income", "expense") else "expense"
        self.txn_id = txn_id

    def build_ui(self):
        app = self.app
        pal = palette(app)
        currency = app.settings.currency
        symbol = CURRENCIES.get(currency, CURRENCIES["MGA"])["symbol"]
        self._txn = app.db.get_transaction(self.txn_id) if self.txn_id else None
        editing = self._txn is not None
        root = MDBoxLayout(orientation="vertical", md_bg_color=pal["bg"])
        title = "Modifier la transaction" if editing else "Nouvelle transaction"
        root.add_widget(self.make_toolbar(title, back=True))
        if self.txn_id and not editing:
            scroll, body = self.scroll_body()
            root.add_widget(scroll)
            body.add_widget(empty_state(
                app, "alert-circle", "Transaction introuvable",
                "Cette transaction a peut-être été supprimée.",
                action_text="Retour", on_action=app.back, height=dp(210),
            ))
            self.set_root(root)
            return
        scroll, body = self.scroll_body(pad_top=dp(4))
        root.add_widget(scroll)

        self._type = self._txn["type"] if editing else self.tx_type
        body.add_widget(segment_control(
            app,
            [("expense", "Dépense", None), ("income", "Revenu", None)],
            self._type, self._on_type_change,
        ))

        cat_id = self._txn["category_id"] if editing else None
        options, cat_id = _category_options(app, self._type, cat_id)
        self._category_field = SelectorField(
            app, "Catégorie", options, selected=cat_id,
        )
        body.add_widget(self._category_field)

        self._amount_field = text_field(
            app, f"Montant ({symbol})",
            text=(app.input_amount_text(self._txn["amount_minor"]) if editing else ""),
            input_filter=amount_filter,
        )
        body.add_widget(self._amount_field)
        self._date_field = DateField(
            app, "Date",
            value=(self._txn["date"] if editing else today().isoformat()),
        )
        body.add_widget(self._date_field)
        self._payment_field = SelectorField(
            app, "Moyen de paiement",
            [(m, m, None) for m in PAYMENT_METHODS],
            selected=(self._txn.get("payment_method") or PAYMENT_METHODS[0])
            if editing else PAYMENT_METHODS[0],
        )
        body.add_widget(self._payment_field)
        self._description_field = text_field(
            app, "Description (ex. Courses, Salaire…)",
            text=(self._txn.get("description") or "") if editing else "",
            max_text_length=120,
        )
        body.add_widget(self._description_field)
        self._note_field = text_field(
            app, "Note (optionnelle)",
            text=(self._txn.get("note") or "") if editing else "",
            max_text_length=500,
        )
        body.add_widget(self._note_field)

        if editing and self._txn.get("recurring_id"):
            body.add_widget(info_banner(
                app,
                "Cette transaction a été générée par une récurrence. La "
                "modifier ici ne change pas la récurrence elle-même.",
                tone="blue", icon_name="repeat",
            ))

        body.add_widget(primary_button(
            app, "Enregistrer", self._save, height=48,
        ))
        if editing:
            delete_btn = secondary_button(
                app, "Supprimer la transaction", self._delete_confirm,
                color=pal["red"],
            )
            delete_btn.size_hint = (1, None)
            delete_btn.height = dp(44)
            body.add_widget(delete_btn)
        self.set_root(root)

    def _on_type_change(self, value):
        self._type = value
        options, selected = _category_options(self.app, value)
        if self._category_field is not None:
            self._category_field.set_options(options, selected=selected)

    def _save(self):
        app = self.app
        try:
            amount = parse_amount(self._amount_field.text, app.settings.currency)
        except ValueError as exc:
            self.snack(str(exc))
            return
        category_id = self._category_field.value
        if category_id is None:
            self.snack("Choisissez une catégorie.")
            return
        date_value = self._date_field.value
        payment = self._payment_field.value or PAYMENT_METHODS[0]
        description = (self._description_field.text or "").strip()
        note = (self._note_field.text or "").strip()
        try:
            if self._txn is not None:
                app.db.update_transaction(
                    self._txn["id"], type=self._type, amount_minor=amount,
                    date=date_value, category_id=category_id,
                    description=description, payment_method=payment, note=note,
                )
                message = "Transaction modifiée."
            else:
                app.db.add_transaction(
                    self._type, amount, date_value, category_id,
                    description=description, payment_method=payment, note=note,
                )
                message = "Transaction enregistrée."
        except ValueError as exc:
            self.snack(str(exc))
            return
        self.snack(message)
        app.back()

    def _delete_confirm(self):
        if self._txn is None:
            return
        self.app.dialogs.confirm(
            "Supprimer la transaction",
            "Cette transaction sera définitivement supprimée. Les totaux et "
            "budgets seront recalculés.",
            self._do_delete, confirm_text="Supprimer", destructive=True,
        )

    def _do_delete(self):
        self.app.db.delete_transaction(self._txn["id"])
        self.snack("Transaction supprimée.")
        self.app.back()


class BudgetFormScreen(BaseScreen):
    name = "budget_form"

    def __init__(self, app, **kwargs):
        super().__init__(app, **kwargs)
        self.budget_id = None
        self._year = date.today().year
        self._month = date.today().month
        self._budget = None
        self._category_field = None
        self._amount_field = None

    def load(self, budget_id=None, year=None, month=None):
        self.budget_id = budget_id
        if year is not None and month is not None:
            try:
                self._year, self._month = int(year), int(month)
            except (TypeError, ValueError):
                ref = date.today()
                self._year, self._month = ref.year, ref.month

    def build_ui(self):
        app = self.app
        pal = palette(app)
        currency = app.settings.currency
        symbol = CURRENCIES.get(currency, CURRENCIES["MGA"])["symbol"]
        self._budget = app.db.get_budget(self.budget_id) if self.budget_id else None
        editing = self._budget is not None
        if editing:
            self._year = int(self._budget["year"])
            self._month = int(self._budget["month"])
        root = MDBoxLayout(orientation="vertical", md_bg_color=pal["bg"])
        title = "Modifier le budget" if editing else "Nouveau budget"
        root.add_widget(self.make_toolbar(title, back=True))
        if self.budget_id and not editing:
            scroll, body = self.scroll_body()
            root.add_widget(scroll)
            body.add_widget(empty_state(
                app, "alert-circle", "Budget introuvable",
                "Ce budget a peut-être été supprimé.",
                action_text="Retour", on_action=app.back, height=dp(210),
            ))
            self.set_root(root)
            return
        scroll, body = self.scroll_body(pad_top=dp(4))
        root.add_widget(scroll)

        month_card = MDCard(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(52),
            padding=[dp(14), dp(8), dp(14), dp(8)],
            spacing=dp(8),
            radius=[dp(14)] * 4,
            md_bg_color=pal["surface"],
            elevation=0,
            ripple_behavior=False,
        )
        month_card.add_widget(label(
            app, "Mois concerné", size=11, color=pal["muted"],
            adaptive=False, size_hint=(1, 1), valign="middle",
        ))
        month_card.add_widget(label(
            app, month_label(self._year, self._month), size=13, bold=True,
            color=pal["text"], halign="right", adaptive=False,
            size_hint=(None, 1), width=dp(150), valign="middle",
        ))
        body.add_widget(month_card)

        body.add_widget(field_label(app, "Catégorie de dépenses"))
        cat_id = self._budget["category_id"] if editing else None
        options, cat_id = _category_options(app, "expense", cat_id)
        self._category_field = SelectorField(
            app, "Catégorie", options, selected=cat_id,
            on_change=self._on_category_change,
        )
        body.add_widget(self._category_field)

        self._amount_field = text_field(
            app, f"Plafond mensuel ({symbol})",
            text=(app.input_amount_text(self._budget["limit_minor"]) if editing else ""),
            input_filter=amount_filter,
        )
        body.add_widget(self._amount_field)
        body.add_widget(label(
            app,
            "Le plafond s'applique aux dépenses de cette catégorie pendant le "
            "mois sélectionné. Les alertes se déclenchent à 70 %, 90 % et "
            "100 %.",
            size=10.5, color=pal["muted"], adaptive=True,
        ))

        body.add_widget(primary_button(
            app, "Enregistrer", self._save, height=48,
        ))
        if editing:
            delete_btn = secondary_button(
                app, "Supprimer ce budget", self._delete_confirm,
                color=pal["red"],
            )
            delete_btn.size_hint = (1, None)
            delete_btn.height = dp(44)
            body.add_widget(delete_btn)
        self.set_root(root)

    def _on_category_change(self, value):
        if self._amount_field is None or self._budget is not None:
            return
        try:
            items = self.app.db.budget_status(self._year, self._month)
        except Exception:
            return
        for item in items:
            if item["category_id"] == value:
                self._amount_field.text = self.app.input_amount_text(
                    item["limit_minor"]
                )
                break

    def _save(self):
        app = self.app
        category_id = self._category_field.value
        if category_id is None:
            self.snack("Choisissez une catégorie.")
            return
        try:
            limit = parse_amount(self._amount_field.text, app.settings.currency)
        except ValueError as exc:
            self.snack(str(exc))
            return
        try:
            items = app.db.budget_status(self._year, self._month)
        except Exception:
            items = []
        conflict = None
        for item in items:
            if item["category_id"] != category_id:
                continue
            if self._budget is None or item["id"] != self._budget["id"]:
                conflict = item
            break
        if conflict is not None:
            month_text = month_label(self._year, self._month)
            text = (
                f"Un budget existe déjà pour « {conflict['category_name']} » "
                f"en {month_text} (plafond : {app.fmt(conflict['limit_minor'])}). "
                "Voulez-vous le remplacer par ce nouveau plafond ?"
            )
            self.app.dialogs.confirm(
                "Budget existant", text,
                lambda c=conflict: self._persist(category_id, limit, conflict=c),
                confirm_text="Remplacer",
            )
            return
        self._persist(category_id, limit)

    def _persist(self, category_id, limit, conflict=None):
        app = self.app
        try:
            app.db.upsert_budget(self._year, self._month, category_id, limit)
            if conflict is not None and self._budget is not None:
                app.db.delete_budget(self._budget["id"])
        except ValueError as exc:
            self.snack(str(exc))
            return
        if conflict is not None and self._budget is not None:
            self.snack("Budget déplacé vers la nouvelle catégorie.")
        elif self._budget is not None:
            self.snack("Budget modifié.")
        else:
            self.snack("Budget enregistré.")
        app.back()

    def _delete_confirm(self):
        if self._budget is None:
            return
        self.app.dialogs.confirm(
            "Supprimer le budget",
            "Le plafond de cette catégorie sera retiré pour ce mois. Les "
            "transactions existantes sont conservées.",
            self._do_delete, confirm_text="Supprimer", destructive=True,
        )

    def _do_delete(self):
        self.app.db.delete_budget(self._budget["id"])
        self.snack("Budget supprimé.")
        self.app.back()
