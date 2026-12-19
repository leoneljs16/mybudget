"""Écran « Plus » : accès aux sections secondaires et réglages."""

from kivy.metrics import dp

from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.card import MDCard

from components.cards import section_header
from components.theme import palette
from components.ui import icon, label
from config import APP_NAME, APP_TAGLINE, APP_VERSION
from screens.base import BaseScreen, nav_row


class MoreScreen(BaseScreen):
    name = "more"

    def build_ui(self):
        app = self.app
        pal = palette(app)
        root = MDBoxLayout(orientation="vertical", md_bg_color=pal["bg"])
        root.add_widget(self.make_toolbar("Plus", back=False))
        scroll, body = self.scroll_body(pad_top=dp(2))
        root.add_widget(scroll)

        body.add_widget(section_header(app, "Suivi financier",
                                       icon_name="view-grid-outline"))
        rows = [
            ("cash-plus", "Revenus", "Tous vos revenus par mois", "emerald",
             lambda: app.go("income")),
            ("cash-minus", "Dépenses", "Toutes vos dépenses par mois", "red",
             lambda: app.go("expenses")),
            ("hand-coin", "Dettes et créances", "Ce que vous devez ou ce qu'on vous doit",
             "amber", lambda: app.go("debts")),
            ("repeat", "Récurrences", "Revenus et dépenses automatiques", "blue",
             lambda: app.go("recurring")),
            ("chart-bar", "Statistiques", "Analyses par période et graphiques",
             "blue", lambda: app.go("statistics")),
            ("calendar", "Calendrier", "Mouvements et échéances jour par jour",
             "emerald", lambda: app.go("calendar")),
        ]
        for icon_name, title, subtitle, tint, callback in rows:
            body.add_widget(nav_row(
                app, icon_name, title, subtitle, tint, callback,
            ))

        body.add_widget(section_header(app, "Application",
                                       icon_name="cog-outline"))
        body.add_widget(nav_row(
            app, "cog", "Réglages",
            "Devise, thème, sécurité, sauvegardes et exports",
            "navy", lambda: app.go("settings"),
        ))

        about = MDCard(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(70),
            padding=[dp(14), dp(10), dp(14), dp(10)],
            spacing=dp(10),
            radius=[dp(16)] * 4,
            md_bg_color=pal["surface"],
            elevation=0,
            ripple_behavior=False,
        )
        about.add_widget(icon("wallet", pal["emerald"], size=26,
                              size_hint=(None, 1), width=dp(30)))
        col = MDBoxLayout(orientation="vertical", size_hint_x=1, spacing=dp(1))
        col.add_widget(label(
            app, APP_NAME, size=13, bold=True, color=pal["text"],
            adaptive=False, size_hint_y=None, height=dp(19), valign="middle",
        ))
        col.add_widget(label(
            app, APP_TAGLINE, size=10, color=pal["muted"], adaptive=False,
            size_hint_y=None, height=dp(15), valign="middle", max_chars=42,
        ))
        col.add_widget(label(
            app, f"Version {APP_VERSION} · 100 % hors ligne", size=9.5,
            color=pal["muted"], adaptive=False, size_hint_y=None,
            height=dp(14), valign="middle", max_chars=42,
        ))
        about.add_widget(col)
        body.add_widget(about)
        self.set_root(root)
