"""Écrans des transactions récurrentes."""

from kivy.metrics import dp

from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.card import MDCard
from kivymd.uix.selectioncontrol import MDSwitch

from components.cards import empty_state, info_banner, section_header
from components.inputs import (
    DateField,
    SelectorField,
    amount_filter,
    field_label,
    segment_control,
    text_field,
)
from components.theme import hex_rgba, palette
from components.ui import (
    icon,
    icon_badge,
    label,
    primary_button,
    secondary_button,
)
from config import PAYMENT_METHODS, RECURRING_FREQUENCIES
from screens.base import BaseScreen, switch_row
from utils.dates import add_days, date_label, today
from utils.money import CURRENCIES, parse_amount

FREQUENCY_LABELS = dict(RECURRING_FREQUENCIES)


def _category_options(app, txn_type, selected_id=None):
    cats = app.db.list_categories(txn_type)
    options = [(c["id"], c["name"], c.get("icon")) for c in cats]
    if selected_id is not None and not any(opt[0] == selected_id for opt in options):
        selected_id = options[0][0] if options else None
    if selected_id is None and options:
        selected_id = options[0][0]
    return options, selected_id


class RecurringScreen(BaseScreen):
    name = "recurring"

    def build_ui(self):
        app = self.app
        pal = palette(app)
        root = MDBoxLayout(orientation="vertical", md_bg_color=pal["bg"])
        root.add_widget(self.make_toolbar(
            "Récurrences", back=True,
            actions=[("plus", lambda *a: app.go("recurring_form"))],
        ))
        scroll, body = self.scroll_body(pad_top=dp(4))
        root.add_widget(scroll)

        body.add_widget(info_banner(
            app,
            "Les transactions récurrentes actives sont créées automatiquement "
            "à leur date prévue (salaire, loyer, abonnements…).",
            tone="blue", icon_name="repeat",
        ))
        items = app.db.list_recurring()
        if not items:
            body.add_widget(empty_state(
                app, "repeat", "Aucune récurrence",
                "Ajoutez vos revenus et dépenses réguliers pour ne plus les "
                "saisir chaque mois.",
                action_text="Ajouter une récurrence",
                on_action=lambda: app.go("recurring_form"),
                height=dp(230),
            ))
        else:
            active_count = sum(1 for r in items if r.get("active"))
            body.add_widget(section_header(
                app, f"{len(items)} récurrence(s) · {active_count} active(s)",
            ))
            for rec in items:
                body.add_widget(self._recurring_card(rec, pal))
        self.set_root(root)

    def _recurring_card(self, rec, pal):
        app = self.app
        is_income = rec["type"] == "income"
        cat_color = rec.get("category_color") or pal["emerald"]
        active = bool(rec.get("active"))
        card = MDCard(
            orientation="vertical",
            size_hint_y=None,
            height=dp(118),
            padding=[dp(14), dp(10), dp(12), dp(10)],
            spacing=dp(5),
            radius=[dp(18)] * 4,
            md_bg_color=pal["surface"],
            elevation=0,
            ripple_behavior=True,
        )
        card.on_release = lambda *a, r=rec: app.go(
            "recurring_form", recurring_id=r["id"]
        )

        top = MDBoxLayout(size_hint_y=None, height=dp(40), spacing=dp(10))
        top.add_widget(icon_badge(
            rec.get("category_icon") or "repeat", cat_color,
            hex_rgba(cat_color, 0.24 if pal["is_dark"] else 0.14), size=38,
        ))
        middle = MDBoxLayout(orientation="vertical", size_hint_x=1, spacing=dp(1))
        middle.add_widget(label(
            app, rec.get("description") or rec.get("category_name") or "—",
            size=12.5, bold=True, color=pal["text"], adaptive=False,
            size_hint_y=None, height=dp(18), valign="middle",
            max_chars=22, opacity=1.0 if active else 0.55,
        ))
        middle.add_widget(label(
            app,
            ("Revenu" if is_income else "Dépense") + " · "
            + app.fmt(int(rec["amount_minor"]), show_sign=False),
            size=10.5, bold=True,
            color=pal["emerald"] if is_income else pal["red"],
            adaptive=False, size_hint_y=None, height=dp(16), valign="middle",
        ))
        top.add_widget(middle)
        switch = MDSwitch(active=active, pos_hint={"center_y": 0.5})
        switch.size_hint = (None, 1)
        switch.width = dp(40)
        switch.bind(active=lambda inst, value, r=rec: self._toggle(r, value))
        top.add_widget(switch)
        card.add_widget(top)

        schedule = (
            f"{FREQUENCY_LABELS.get(rec['frequency'], rec['frequency'])}"
            f" · Prochaine : {date_label(rec['next_date'])}"
        )
        if rec.get("end_date"):
            schedule += f" · Fin : {date_label(rec['end_date'])}"
        card.add_widget(label(
            app, schedule, size=10, color=pal["muted"], adaptive=False,
            size_hint_y=None, height=dp(16), valign="middle", max_chars=48,
        ))
        sub = rec.get("payment_method") or "Espèces"
        sub += f" · {rec.get('category_name') or ''}"
        if not active:
            sub += " · En pause"
        card.add_widget(label(
            app, sub, size=9.5, color=pal["muted"], adaptive=False,
            size_hint_y=None, height=dp(15), valign="middle", max_chars=48,
        ))
        return card

    def _toggle(self, rec, value):
        try:
            self.app.db.set_recurring_active(rec["id"], bool(value))
        except ValueError as exc:
            self.snack(str(exc))
            return
        rec["active"] = 1 if value else 0
        self.snack("Récurrence activée." if value else "Récurrence mise en pause.")
        self.schedule(self.refresh, 0.15)


class RecurringFormScreen(BaseScreen):
    name = "recurring_form"

    def __init__(self, app, **kwargs):
        super().__init__(app, **kwargs)
        self.recurring_id = None
        self._rec = None
        self._type = "expense"
        self._end_active = False
        self._active = True
        self._description_field = None
        self._amount_field = None
        self._category_field = None
        self._payment_field = None
        self._frequency_field = None
        self._start_field = None
        self._end_field = None

    def load(self, recurring_id=None):
        self.recurring_id = recurring_id

    def build_ui(self):
        app = self.app
        pal = palette(app)
        currency = app.settings.currency
        symbol = CURRENCIES.get(currency, CURRENCIES["MGA"])["symbol"]
        self._rec = (
            app.db.get_recurring(self.recurring_id) if self.recurring_id else None
        )
        editing = self._rec is not None
        root = MDBoxLayout(orientation="vertical", md_bg_color=pal["bg"])
        title = "Modifier la récurrence" if editing else "Nouvelle récurrence"
        root.add_widget(self.make_toolbar(title, back=True))
        if self.recurring_id and not editing:
            scroll, body = self.scroll_body()
            root.add_widget(scroll)
            body.add_widget(empty_state(
                app, "alert-circle", "Récurrence introuvable",
                "Cet élément a peut-être été supprimé.",
                action_text="Retour", on_action=app.back, height=dp(210),
            ))
            self.set_root(root)
            return
        scroll, body = self.scroll_body(pad_top=dp(4))
        root.add_widget(scroll)

        self._type = self._rec["type"] if editing else "expense"
        body.add_widget(segment_control(
            app,
            [("expense", "Dépense", None), ("income", "Revenu", None)],
            self._type, self._on_type_change,
        ))

        cat_id = self._rec["category_id"] if editing else None
        options, cat_id = _category_options(app, self._type, cat_id)
        self._category_field = SelectorField(
            app, "Catégorie", options, selected=cat_id,
        )
        body.add_widget(self._category_field)

        self._description_field = text_field(
            app, "Description (ex. Loyer, Salaire…)",
            text=(self._rec.get("description") or "") if editing else "",
            max_text_length=120,
        )
        body.add_widget(self._description_field)

        self._amount_field = text_field(
            app, f"Montant ({symbol})",
            text=(app.input_amount_text(self._rec["amount_minor"]) if editing else ""),
            input_filter=amount_filter,
        )
        body.add_widget(self._amount_field)

        self._payment_field = SelectorField(
            app, "Moyen de paiement",
            [(m, m, None) for m in PAYMENT_METHODS],
            selected=(self._rec.get("payment_method") or PAYMENT_METHODS[0])
            if editing else PAYMENT_METHODS[0],
        )
        body.add_widget(self._payment_field)

        self._frequency_field = SelectorField(
            app, "Fréquence",
            [(value, text, None) for value, text in RECURRING_FREQUENCIES],
            selected=(self._rec.get("frequency") or "monthly")
            if editing else "monthly",
        )
        body.add_widget(self._frequency_field)

        self._start_field = DateField(
            app, "Date de début (première échéance)",
            value=(self._rec["start_date"] if editing else today().isoformat()),
        )
        body.add_widget(self._start_field)

        self._end_active = bool(editing and self._rec.get("end_date"))
        body.add_widget(field_label(app, "Fin de la récurrence"))
        body.add_widget(switch_row(
            app, "Date de fin",
            "Désactivé : la récurrence continue sans limite",
            active=self._end_active,
            on_change=self._on_end_toggle, height=54,
        ))
        end_default = (
            self._rec["end_date"] if editing and self._rec.get("end_date")
            else add_days(today(), 365).isoformat()
        )
        self._end_field = DateField(app, "Date de fin", value=end_default)
        self._end_field.disabled = not self._end_active
        self._end_field.opacity = 1.0 if self._end_active else 0.45
        body.add_widget(self._end_field)

        self._active = bool(self._rec.get("active", 1)) if editing else True
        body.add_widget(switch_row(
            app, "Active",
            "Les occurrences sont générées automatiquement",
            active=self._active, on_change=self._on_active_toggle, height=54,
        ))

        if editing:
            body.add_widget(info_banner(
                app,
                "Les transactions déjà générées restent dans l'historique. "
                "Modifier la date de début ou la fréquence recalcule la "
                "prochaine échéance.",
                tone="blue", icon_name="information",
            ))

        body.add_widget(primary_button(
            app, "Enregistrer", self._save, height=48,
        ))
        if editing:
            delete_btn = secondary_button(
                app, "Supprimer la récurrence", self._delete_confirm,
                color=pal["red"],
            )
            delete_btn.size_hint = (1, None)
            delete_btn.height = dp(44)
            body.add_widget(delete_btn)
        self.set_root(root)

    def _category_options_for(self, txn_type, selected_id=None):
        return _category_options(self.app, txn_type, selected_id)

    def _on_type_change(self, value):
        self._type = value
        options, selected = self._category_options_for(value)
        if self._category_field is not None:
            self._category_field.set_options(options, selected=selected)

    def _on_end_toggle(self, value):
        self._end_active = bool(value)
        if self._end_field is not None:
            self._end_field.disabled = not self._end_active
            self._end_field.opacity = 1.0 if self._end_active else 0.45

    def _on_active_toggle(self, value):
        self._active = bool(value)

    def _save(self):
        app = self.app
        description = (self._description_field.text or "").strip()
        if not description:
            self.snack("La description est obligatoire.")
            return
        try:
            amount = parse_amount(self._amount_field.text, app.settings.currency)
        except ValueError as exc:
            self.snack(str(exc))
            return
        category_id = self._category_field.value
        if category_id is None:
            self.snack("Choisissez une catégorie.")
            return
        payment = self._payment_field.value or PAYMENT_METHODS[0]
        frequency = self._frequency_field.value or "monthly"
        start_date = self._start_field.value
        end_date = self._end_field.value if self._end_active else None
        try:
            if self._rec is not None:
                rec = self._rec
                fields = {
                    "type": self._type,
                    "amount_minor": amount,
                    "category_id": category_id,
                    "description": description,
                    "payment_method": payment,
                    "end_date": end_date,
                    "active": 1 if self._active else 0,
                }
                if frequency != rec["frequency"]:
                    fields["frequency"] = frequency
                if start_date != rec["start_date"]:
                    fields["start_date"] = start_date
                app.db.update_recurring(rec["id"], **fields)
                message = "Récurrence modifiée."
            else:
                app.db.add_recurring(
                    self._type, amount, category_id, description, payment,
                    frequency, start_date, end_date=end_date,
                    active=1 if self._active else 0,
                )
                message = "Récurrence ajoutée."
        except ValueError as exc:
            self.snack(str(exc))
            return
        try:
            app.recurring.process_due()
        except Exception:
            pass
        self.snack(message)
        app.back()

    def _delete_confirm(self):
        if self._rec is None:
            return
        self.app.dialogs.confirm(
            "Supprimer la récurrence",
            "Les occurrences futures ne seront plus créées. Les transactions "
            "déjà générées sont conservées.",
            self._do_delete, confirm_text="Supprimer", destructive=True,
        )

    def _do_delete(self):
        self.app.db.delete_recurring(self._rec["id"])
        self.snack("Récurrence supprimée.")
        self.app.back()
