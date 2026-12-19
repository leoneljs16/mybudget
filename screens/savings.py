"""Écrans d'épargne : liste des objectifs, détail, formulaires."""

from datetime import date

from kivy.metrics import dp

from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.card import MDCard
from kivymd.uix.selectioncontrol import MDSwitch

from components.cards import (
    GOAL_STATE_META,
    empty_state,
    goal_card,
    info_banner,
    section_header,
)
from components.inputs import (
    DateField,
    amount_filter,
    field_label,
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
from screens.base import BaseScreen, switch_row
from utils.dates import add_months, date_label, parse_date, today
from utils.money import CURRENCIES, format_amount, parse_amount


class SavingsScreen(BaseScreen):
    name = "savings"

    def build_ui(self):
        app = self.app
        pal = palette(app)
        overview = app.finance.savings_overview()
        root = MDBoxLayout(orientation="vertical", md_bg_color=pal["bg"])
        root.add_widget(self.make_toolbar(
            "Épargne", back=False,
            actions=[("plus", lambda *a: app.go("goal_form"))],
        ))
        scroll, body = self.scroll_body(pad_top=dp(6))
        root.add_widget(scroll)

        if overview["count"]:
            total_saved = overview["total_saved_minor"]
            total_target = overview["total_target_minor"]
            progress = overview["progress"]
            card = MDCard(
                orientation="vertical",
                size_hint_y=None,
                height=dp(154),
                padding=[dp(16), dp(13), dp(16), dp(13)],
                spacing=dp(5),
                radius=[dp(20)] * 4,
                md_bg_color=pal["surface"],
                elevation=0,
                ripple_behavior=False,
            )
            top = MDBoxLayout(size_hint_y=None, height=dp(22), spacing=dp(8))
            top.add_widget(label(
                app, "Épargne totale", size=11.5, bold=True,
                color=pal["muted"], adaptive=False, size_hint=(1, 1),
                valign="middle",
            ))
            top.add_widget(chip(
                app, f"{progress:.0f} %".replace(".", ","),
                fg=pal["emerald"],
                bg=hex_rgba(pal["emerald"], 0.24 if pal["is_dark"] else 0.14),
                size=10,
            ))
            card.add_widget(top)
            card.add_widget(label(
                app, app.fmt(total_saved), size=24, bold=True,
                color=pal["emerald"], adaptive=False, size_hint_y=None,
                height=dp(36), valign="middle", max_chars=22,
            ))
            card.add_widget(label(
                app, f"sur {app.fmt(total_target)} planifiés", size=10.5,
                color=pal["muted"], adaptive=False, size_hint_y=None,
                height=dp(16), valign="middle",
            ))
            card.add_widget(progress_bar(app, min(progress, 100),
                                         color=pal["emerald"], height=9))
            footer = MDBoxLayout(size_hint_y=None, height=dp(17), spacing=dp(8))
            footer.add_widget(label(
                app,
                f"{overview['count']} objectif(s) · {overview['reached']} atteint(s)",
                size=10.5, color=pal["muted"], adaptive=False,
                size_hint=(1, 1), valign="middle",
            ))
            footer.add_widget(label(
                app, "Reste " + app.fmt(overview["remaining_minor"]),
                size=10.5, color=pal["muted"], halign="right",
                adaptive=False, size_hint=(None, 1), width=dp(130),
                valign="middle",
            ))
            card.add_widget(footer)
            body.add_widget(card)
            body.add_widget(section_header(
                app, "Mes objectifs", action_text="Ajouter",
                on_action=lambda: app.go("goal_form"),
            ))
            for goal in overview["goals"]:
                body.add_widget(goal_card(
                    app, goal,
                    on_release=(lambda g=goal: app.go("savings_detail", goal_id=g["id"])),
                ))
        else:
            body.add_widget(empty_state(
                app, "piggy-bank", "Aucun objectif d'épargne",
                "Créez un objectif et déposez de l'argent régulièrement "
                "pour le concrétiser.",
                action_text="Créer un objectif",
                on_action=lambda: app.go("goal_form"),
                height=dp(230),
            ))
        self.set_root(root)


class SavingsDetailScreen(BaseScreen):
    name = "savings_detail"

    def __init__(self, app, **kwargs):
        super().__init__(app, **kwargs)
        self.goal_id = None

    def load(self, goal_id=None):
        self.goal_id = goal_id

    def build_ui(self):
        app = self.app
        pal = palette(app)
        goal = app.finance.goal_detail(self.goal_id) if self.goal_id else None
        root = MDBoxLayout(orientation="vertical", md_bg_color=pal["bg"])
        if not goal:
            root.add_widget(self.make_toolbar("Objectif", back=True))
            scroll, body = self.scroll_body()
            root.add_widget(scroll)
            body.add_widget(empty_state(
                app, "alert-circle", "Objectif introuvable",
                "Cet objectif a peut-être été supprimé.",
                action_text="Retour à l'épargne",
                on_action=lambda: app.switch_tab("savings"),
                height=dp(220),
            ))
            self.set_root(root)
            return

        root.add_widget(self.make_toolbar(goal["name"][:26], back=True))
        scroll, body = self.scroll_body(pad_top=dp(4))
        root.add_widget(scroll)

        state = goal.get("state") or "active"
        state_text, tint = GOAL_STATE_META.get(state, ("En cours", "blue"))
        accent = {
            "blue": pal["blue"], "amber": pal["amber"],
            "red": pal["red"], "emerald": pal["emerald"],
        }[tint]
        saved = int(goal["saved_minor"])
        target = int(goal["target_minor"])
        progress = float(goal.get("progress", 0) or 0)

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
            "flag-checkered" if state == "reached" else "piggy-bank",
            accent, hex_rgba(accent, 0.24 if pal["is_dark"] else 0.14),
            size=38,
        ))
        top.add_widget(label(
            app, goal["name"], size=14.5, bold=True, adaptive=False,
            size_hint=(1, 1), valign="middle",
        ))
        top.add_widget(chip(
            app, state_text, fg=accent,
            bg=hex_rgba(accent, 0.24 if pal["is_dark"] else 0.14), size=9.5,
        ))
        hero.add_widget(top)
        hero.add_widget(label(
            app, app.fmt(saved), size=25, bold=True, color=accent,
            adaptive=False, size_hint_y=None, height=dp(36), valign="middle",
            max_chars=22,
        ))
        hero.add_widget(label(
            app, f"sur {app.fmt(target)} · {progress:.0f} %".replace(" %", " %"),
            size=10.5, color=pal["muted"], adaptive=False, size_hint_y=None,
            height=dp(16), valign="middle",
        ))
        hero.add_widget(progress_bar(app, min(progress, 100), color=accent, height=10))
        if goal.get("deadline"):
            hero.add_widget(label(
                app, "Échéance : " + date_label(goal["deadline"]), size=10.5,
                color=pal["muted"], adaptive=False, size_hint_y=None,
                height=dp(17), valign="middle",
            ))
        if goal.get("note"):
            hero.add_widget(label(
                app, goal["note"], size=11, color=pal["muted"],
            ))
        body.add_widget(hero)

        actions = MDBoxLayout(size_hint_y=None, height=dp(46), spacing=dp(8))
        dep = primary_button(app, "Déposer", self._deposit, height=46)
        dep.size_hint_x = 1
        actions.add_widget(dep)
        wd = primary_button(app, "Retirer", self._withdraw,
                            color=pal["amber"], height=46)
        wd.size_hint_x = 1
        actions.add_widget(wd)
        body.add_widget(actions)

        manage = MDBoxLayout(size_hint_y=None, height=dp(42), spacing=dp(4))
        edit_btn = secondary_button(app, "Modifier l'objectif", self._edit,
                                    color=pal["blue"])
        edit_btn.size_hint = (1, 1)
        manage.add_widget(edit_btn)
        del_btn = secondary_button(app, "Supprimer", self._delete_confirm,
                                   color=pal["red"])
        del_btn.size_hint = (1, 1)
        manage.add_widget(del_btn)
        body.add_widget(manage)

        body.add_widget(section_header(app, "Historique"))
        txns = goal.get("transactions") or []
        if not txns:
            body.add_widget(info_banner(
                app,
                "Aucun mouvement pour l'instant. Enregistrez un premier dépôt "
                "pour faire avancer cet objectif.",
                tone="blue", icon_name="information",
            ))
        else:
            for txn in txns:
                body.add_widget(self._history_row(txn, pal))
        self.set_root(root)

    def _history_row(self, txn, pal):
        app = self.app
        amount = int(txn["amount_minor"])
        deposit = amount >= 0
        color = pal["emerald"] if deposit else pal["amber"]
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
            "arrow-down" if deposit else "arrow-up", color,
            hex_rgba(color, 0.24 if pal["is_dark"] else 0.14), size=34,
        ))
        middle = MDBoxLayout(orientation="vertical", size_hint_x=1, spacing=dp(1))
        middle.add_widget(label(
            app, "Dépôt" if deposit else "Retrait", size=12.5, bold=True,
            adaptive=False, size_hint_y=None, height=dp(18), valign="middle",
        ))
        sub = date_label(txn["date"])
        if txn.get("note"):
            sub += " · " + txn["note"]
        middle.add_widget(label(
            app, sub, size=9.8, color=pal["muted"], adaptive=False,
            size_hint_y=None, height=dp(15), valign="middle", max_chars=34,
        ))
        row.add_widget(middle)
        row.add_widget(label(
            app, app.fmt(amount, show_sign=True), size=12, bold=True,
            color=color, halign="right", adaptive=False,
            size_hint=(None, 1), width=dp(98), valign="middle", max_chars=14,
        ))
        row.add_widget(icon_button(
            "trash-can-outline", (lambda t=txn: self._confirm_delete_txn(t)),
            pal["muted"], size=18, width=dp(34),
        ))
        return row

    def _deposit(self):
        self.app.go("savings_txn_form", goal_id=self.goal_id, kind="deposit")

    def _withdraw(self):
        self.app.go("savings_txn_form", goal_id=self.goal_id, kind="withdraw")

    def _edit(self):
        self.app.go("goal_form", goal_id=self.goal_id)

    def _delete_confirm(self):
        self.app.dialogs.confirm(
            "Supprimer l'objectif",
            "L'objectif et tout son historique de dépôts et retraits seront "
            "définitivement supprimés.",
            self._do_delete, confirm_text="Supprimer", destructive=True,
        )

    def _do_delete(self):
        self.app.db.delete_savings_goal(self.goal_id)
        self.snack("Objectif supprimé.")
        self.app.switch_tab("savings")

    def _confirm_delete_txn(self, txn):
        self.app.dialogs.confirm(
            "Supprimer le mouvement",
            "Ce dépôt/retrait sera retiré de l'historique et le montant "
            "épargné sera recalculé.",
            lambda t=txn: self._do_delete_txn(t),
            confirm_text="Supprimer", destructive=True,
        )

    def _do_delete_txn(self, txn):
        try:
            self.app.db.delete_savings_txn(txn["id"])
        except ValueError as exc:
            self.snack(str(exc))
            return
        self.snack("Mouvement supprimé.")
        self.refresh()


class GoalFormScreen(BaseScreen):
    name = "goal_form"

    def __init__(self, app, **kwargs):
        super().__init__(app, **kwargs)
        self.goal_id = None
        self._goal = None
        self._deadline_active = False
        self._date_field = None
        self._name_field = None
        self._target_field = None
        self._note_field = None

    def load(self, goal_id=None):
        self.goal_id = goal_id

    def build_ui(self):
        app = self.app
        pal = palette(app)
        currency = app.settings.currency
        symbol = CURRENCIES.get(currency, CURRENCIES["MGA"])["symbol"]
        self._goal = app.db.get_goal(self.goal_id) if self.goal_id else None
        root = MDBoxLayout(orientation="vertical", md_bg_color=pal["bg"])
        editing = self._goal is not None
        root.add_widget(self.make_toolbar(
            "Modifier l'objectif" if editing else "Nouvel objectif", back=True,
        ))
        if self.goal_id and not editing:
            scroll, body = self.scroll_body()
            root.add_widget(scroll)
            body.add_widget(empty_state(
                app, "alert-circle", "Objectif introuvable",
                "Cet objectif a peut-être été supprimé.",
                action_text="Retour à l'épargne",
                on_action=lambda: app.switch_tab("savings"),
                height=dp(220),
            ))
            self.set_root(root)
            return
        scroll, body = self.scroll_body(pad_top=dp(4))
        root.add_widget(scroll)

        self._name_field = text_field(
            app, "Nom de l'objectif",
            text=(self._goal["name"] if editing else ""),
            max_text_length=80,
        )
        body.add_widget(self._name_field)
        self._target_field = text_field(
            app, f"Montant cible ({symbol})",
            text=(app.input_amount_text(self._goal["target_minor"]) if editing else ""),
            input_filter=amount_filter,
        )
        body.add_widget(self._target_field)

        self._deadline_active = bool(editing and self._goal.get("deadline"))
        body.add_widget(field_label(app, "Échéance"))
        body.add_widget(switch_row(
            app, "Date limite",
            "Laissez désactivé si aucun terme n'est fixé",
            active=self._deadline_active,
            on_change=self._on_deadline_toggle, height=54,
        ))
        default_deadline = (
            self._goal["deadline"] if editing and self._goal.get("deadline")
            else add_months(today(), 1).isoformat()
        )
        self._date_field = DateField(app, "Échéance", value=default_deadline)
        self._date_field.disabled = not self._deadline_active
        self._date_field.opacity = 1.0 if self._deadline_active else 0.45
        body.add_widget(self._date_field)

        self._note_field = text_field(
            app, "Note (optionnelle)",
            text=(self._goal.get("note") or "" if editing else ""),
            max_text_length=300,
        )
        body.add_widget(self._note_field)

        body.add_widget(primary_button(
            app, "Enregistrer", self._save, height=48,
        ))
        if editing:
            delete_btn = secondary_button(
                app, "Supprimer l'objectif", self._delete_confirm,
                color=pal["red"],
            )
            delete_btn.size_hint = (1, None)
            delete_btn.height = dp(44)
            body.add_widget(delete_btn)
        self.set_root(root)

    def _on_deadline_toggle(self, value):
        self._deadline_active = bool(value)
        if self._date_field is not None:
            self._date_field.disabled = not self._deadline_active
            self._date_field.opacity = 1.0 if self._deadline_active else 0.45

    def _save(self):
        app = self.app
        name = (self._name_field.text or "").strip()
        if not name:
            self.snack("Le nom de l'objectif est obligatoire.")
            return
        try:
            target = parse_amount(self._target_field.text, app.settings.currency)
        except ValueError as exc:
            self.snack(str(exc))
            return
        deadline = self._date_field.value if self._deadline_active else None
        note = (self._note_field.text or "").strip()
        try:
            if self._goal is not None:
                app.db.update_savings_goal(
                    self._goal["id"], name=name, target_minor=target,
                    deadline=deadline, note=note,
                )
                message = "Objectif modifié."
            else:
                app.db.add_savings_goal(
                    name, target, deadline=deadline, note=note,
                )
                message = "Objectif créé."
        except ValueError as exc:
            self.snack(str(exc))
            return
        self.snack(message)
        app.back()

    def _delete_confirm(self):
        if self._goal is None:
            return
        self.app.dialogs.confirm(
            "Supprimer l'objectif",
            "L'objectif et tout son historique de dépôts et retraits seront "
            "définitivement supprimés.",
            self._do_delete, confirm_text="Supprimer", destructive=True,
        )

    def _do_delete(self):
        self.app.db.delete_savings_goal(self._goal["id"])
        self.snack("Objectif supprimé.")
        self.app.switch_tab("savings")


class SavingsTxnFormScreen(BaseScreen):
    name = "savings_txn_form"

    def __init__(self, app, **kwargs):
        super().__init__(app, **kwargs)
        self.goal_id = None
        self.kind = "deposit"
        self._goal = None
        self._amount_field = None
        self._date_field = None
        self._note_field = None

    def load(self, goal_id=None, kind="deposit"):
        self.goal_id = goal_id
        self.kind = kind if kind in ("deposit", "withdraw") else "deposit"

    def build_ui(self):
        app = self.app
        pal = palette(app)
        currency = app.settings.currency
        symbol = CURRENCIES.get(currency, CURRENCIES["MGA"])["symbol"]
        self._goal = app.db.get_goal(self.goal_id) if self.goal_id else None
        deposit = self.kind == "deposit"
        root = MDBoxLayout(orientation="vertical", md_bg_color=pal["bg"])
        title = "Dépôt d'épargne" if deposit else "Retrait d'épargne"
        root.add_widget(self.make_toolbar(title, back=True))
        if not self._goal:
            scroll, body = self.scroll_body()
            root.add_widget(scroll)
            body.add_widget(empty_state(
                app, "alert-circle", "Objectif introuvable",
                "Impossible d'enregistrer ce mouvement.",
                action_text="Retour à l'épargne",
                on_action=lambda: app.switch_tab("savings"),
                height=dp(210),
            ))
            self.set_root(root)
            return
        if not deposit and int(self._goal["saved_minor"]) <= 0:
            scroll, body = self.scroll_body()
            root.add_widget(scroll)
            body.add_widget(info_banner(
                app,
                "Aucune épargne disponible sur cet objectif : un retrait est "
                "impossible pour le moment.",
                tone="amber", icon_name="alert-circle",
            ))
            body.add_widget(empty_state(
                app, "piggy-bank", "Rien à retirer",
                f"Épargne disponible : {app.fmt(self._goal['saved_minor'])}",
                action_text="Retour",
                on_action=app.back, height=dp(190),
            ))
            self.set_root(root)
            return

        scroll, body = self.scroll_body(pad_top=dp(4))
        root.add_widget(scroll)

        accent = pal["emerald"] if deposit else pal["amber"]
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
            "arrow-down" if deposit else "arrow-up", accent,
            hex_rgba(accent, 0.24 if pal["is_dark"] else 0.14), size=38,
        ))
        head_col = MDBoxLayout(orientation="vertical", size_hint_x=1, spacing=dp(1))
        head_col.add_widget(label(
            app, self._goal["name"], size=13, bold=True, adaptive=False,
            size_hint_y=None, height=dp(19), valign="middle", max_chars=26,
        ))
        head_col.add_widget(label(
            app, "Épargne disponible : " + app.fmt(self._goal["saved_minor"]),
            size=10.5, color=pal["muted"], adaptive=False,
            size_hint_y=None, height=dp(16), valign="middle", max_chars=36,
        ))
        head.add_widget(head_col)
        body.add_widget(head)

        self._amount_field = text_field(
            app, f"Montant ({symbol})", input_filter=amount_filter, height=64,
        )
        body.add_widget(self._amount_field)
        self._date_field = DateField(app, "Date", value=today().isoformat())
        body.add_widget(self._date_field)
        self._note_field = text_field(
            app, "Note (optionnelle)", max_text_length=300,
        )
        body.add_widget(self._note_field)
        body.add_widget(primary_button(
            app, "Enregistrer le dépôt" if deposit else "Enregistrer le retrait",
            self._save, color=accent, height=48,
        ))
        self.set_root(root)

    def _save(self):
        app = self.app
        try:
            amount = parse_amount(self._amount_field.text, app.settings.currency)
        except ValueError as exc:
            self.snack(str(exc))
            return
        date_value = self._date_field.value
        note = (self._note_field.text or "").strip()
        try:
            if self.kind == "deposit":
                app.finance.add_savings_deposit(
                    self.goal_id, amount, date_value, note,
                )
                message = "Dépôt enregistré."
            else:
                app.finance.withdraw_savings(
                    self.goal_id, amount, date_value, note,
                )
                message = "Retrait enregistré."
        except ValueError as exc:
            self.snack(str(exc))
            return
        self.snack(message)
        app.back()
