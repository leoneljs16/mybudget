"""Boîtes de dialogue courantes."""

from kivy.metrics import dp, sp

from kivymd.uix.button import MDFillRoundFlatButton, MDFlatButton
from kivymd.uix.dialog import MDDialog

from components.theme import palette


def _flat(app, text, on_release, color=None):
    pal = palette(app)
    return MDFlatButton(
        text=text,
        theme_text_color="Custom",
        text_color=color or pal["navy"] if not pal["is_dark"] else color or pal["muted"],
        font_size=sp(13),
        on_release=lambda *args: on_release(),
    )


def _filled(app, text, on_release, color=None):
    pal = palette(app)
    btn = MDFillRoundFlatButton(
        text=text,
        md_bg_color=color or pal["emerald"],
        theme_text_color="Custom",
        text_color="#FFFFFF",
        font_size=sp(13),
        on_release=lambda *args: on_release(),
    )
    btn.radius = [dp(20)] * 4
    return btn


class Dialogs:
    def __init__(self, app):
        self.app = app
        self.current = None

    def close(self):
        if self.current is not None:
            try:
                self.current.dismiss()
            except Exception:
                pass
            self.current = None

    def info(self, title, text, button="OK"):
        self.close()
        pal = palette(self.app)
        dialog = MDDialog(
            title=title,
            text=text,
            buttons=[
                _filled(self.app, button, lambda: self._dismiss(dialog))
            ],
        )
        dialog.md_bg_color = pal["surface"]
        self.current = dialog
        dialog.open()
        return dialog

    def confirm(self, title, text, on_confirm, confirm_text="Confirmer",
                cancel_text="Annuler", destructive=False, on_cancel=None):
        self.close()
        pal = palette(self.app)

        def _ok():
            self._dismiss(dialog)
            if on_confirm:
                on_confirm()

        def _cancel():
            self._dismiss(dialog)
            if on_cancel:
                on_cancel()

        color = pal["red"] if destructive else pal["emerald"]
        dialog = MDDialog(
            title=title,
            text=text,
            buttons=[
                _flat(self.app, cancel_text, _cancel),
                _filled(self.app, confirm_text, _ok, color=color),
            ],
        )
        dialog.md_bg_color = pal["surface"]
        self.current = dialog
        dialog.open()
        return dialog

    def add_transaction(self):
        """Choix rapide entre un revenu et une dépense."""
        self.close()
        pal = palette(self.app)

        def choose(kind):
            self._dismiss(dialog)
            self.app.open_transaction_form(tx_type=kind)

        dialog = MDDialog(
            title="Nouvelle transaction",
            text="Que souhaitez-vous enregistrer ?",
            buttons=[
                _flat(self.app, "Annuler", lambda: self._dismiss(dialog)),
                _filled(self.app, "Dépense", lambda: choose("expense"), color=pal["red"]),
                _filled(self.app, "Revenu", lambda: choose("income"), color=pal["emerald"]),
            ],
        )
        dialog.md_bg_color = pal["surface"]
        self.current = dialog
        dialog.open()
        return dialog

    def _dismiss(self, dialog):
        try:
            dialog.dismiss()
        except Exception:
            pass
        if self.current is dialog:
            self.current = None
