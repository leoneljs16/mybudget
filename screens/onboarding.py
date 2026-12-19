"""Écran d'accueil / configuration initiale."""

from kivy.metrics import dp, sp

from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.card import MDCard
from kivymd.uix.label import MDLabel
from kivymd.uix.scrollview import MDScrollView
from kivymd.uix.widget import MDWidget

from components.inputs import SelectorField
from components.theme import hex_rgba, palette
from components.ui import icon, icon_badge, label, primary_button, secondary_button
from config import APP_NAME, APP_TAGLINE
from screens.base import BaseScreen

FEATURES = [
    ("wallet", "Revenus et dépenses", "Suivez chaque mouvement en quelques secondes", "emerald"),
    ("chart-donut", "Budgets mensuels", "Des plafonds par catégorie avec alertes", "blue"),
    ("piggy-bank", "Épargne", "Objectifs, dépôts et retraits", "emerald"),
    ("hand-coin", "Dettes et créances", "Échéances et remboursements suivis", "amber"),
    ("chart-bar", "Statistiques", "Graphiques clairs et rapports PDF / CSV", "blue"),
    ("repeat", "Récurrences", "Loyer, salaire, abonnements automatiques", "navy"),
]

CURRENCY_OPTIONS = [
    ("MGA", "Ariary malgache (Ar)"),
    ("EUR", "Euro (€)"),
    ("USD", "Dollar américain ($)"),
    ("GBP", "Livre sterling (£)"),
]


def _centered(widget):
    row = MDBoxLayout(size_hint_y=None, height=widget.height, spacing=0)
    row.add_widget(MDWidget())
    row.add_widget(widget)
    row.add_widget(MDWidget())
    return row


class OnboardingScreen(BaseScreen):
    name = "onboarding"

    def __init__(self, app, **kwargs):
        super().__init__(app, **kwargs)
        self.step = 0
        self.currency = app.settings.currency

    def build_ui(self):
        pal = palette(self.app)
        root = MDBoxLayout(orientation="vertical", md_bg_color=pal["bg"])

        top = MDBoxLayout(
            size_hint_y=None, height=dp(46),
            padding=[dp(18), dp(6), dp(10), 0], spacing=dp(6),
        )
        top.add_widget(icon("wallet", pal["emerald"], size=22,
                            size_hint=(None, 1), width=dp(26)))
        top.add_widget(label(
            self.app, APP_NAME, size=16, bold=True, color=pal["text"],
            adaptive=False, size_hint=(1, 1), valign="middle",
        ))
        if self.step < 2:
            skip = secondary_button(
                self.app, "Passer", self._finish, color=pal["muted"]
            )
            skip.size_hint = (None, 1)
            skip.width = dp(74)
            skip.font_size = sp(12)
            top.add_widget(skip)
        root.add_widget(top)

        scroll = MDScrollView(size_hint=(1, 1), do_scroll_x=False)
        body = MDBoxLayout(
            orientation="vertical",
            size_hint_y=None,
            adaptive_height=True,
            padding=[dp(24), dp(14), dp(24), dp(16)],
            spacing=dp(12),
        )
        scroll.add_widget(body)
        root.add_widget(scroll)

        if self.step == 0:
            self._build_intro(body, pal)
        elif self.step == 1:
            self._build_features(body, pal)
        else:
            self._build_currency(body, pal)

        dots = MDBoxLayout(
            size_hint_y=None, height=dp(18), spacing=dp(6),
        )
        dots.add_widget(MDWidget())
        for index in range(3):
            dots.add_widget(MDLabel(
                text="●",
                font_size=sp(11),
                theme_text_color="Custom",
                text_color=pal["emerald"] if index == self.step else pal["border"],
                size_hint=(None, 1),
                width=dp(16),
                halign="center",
                valign="middle",
            ))
        dots.add_widget(MDWidget())
        root.add_widget(dots)

        actions = MDBoxLayout(
            size_hint_y=None, height=dp(50),
            padding=[dp(24), 0, dp(24), 0], spacing=dp(10),
        )
        if self.step > 0:
            back_btn = secondary_button(self.app, "Retour", self._back,
                                        color=pal["muted"])
            back_btn.size_hint = (None, 1)
            back_btn.width = dp(90)
            actions.add_widget(back_btn)
        if self.step < 2:
            btn = primary_button(self.app, "Suivant", self._next, height=48)
            btn.size_hint = (1, 1) if self.step > 0 else (1, None)
            if self.step == 0:
                btn.size_hint_y = None
            actions.add_widget(btn)
        else:
            btn = primary_button(self.app, "Commencer", self._finish, height=48)
            btn.size_hint = (1, 1)
            actions.add_widget(btn)
        root.add_widget(actions)
        root.add_widget(MDWidget(size_hint_y=None, height=dp(16)))
        self.set_root(root)

    def _build_intro(self, body, pal):
        badge = MDCard(
            orientation="vertical",
            size_hint=(None, None),
            size=(dp(92), dp(92)),
            radius=[dp(46)] * 4,
            md_bg_color=pal["emerald"],
            elevation=0,
            padding=0,
            ripple_behavior=False,
        )
        badge.add_widget(icon("wallet", "#FFFFFF", size=44, size_hint=(1, 1)))
        body.add_widget(_centered(badge))
        body.add_widget(MDWidget(size_hint_y=None, height=dp(4)))
        body.add_widget(label(
            self.app, APP_NAME, size=30, bold=True, color=pal["text"],
            halign="center",
        ))
        body.add_widget(label(
            self.app, APP_TAGLINE, size=13.5, bold=True,
            color=pal["emerald"], halign="center",
        ))
        body.add_widget(MDWidget(size_hint_y=None, height=dp(2)))
        body.add_widget(label(
            self.app,
            "Suivez vos revenus et vos dépenses, planifiez vos budgets, "
            "atteignez vos objectifs d'épargne et gardez le contrôle de vos "
            "dettes, où que vous soyez.",
            size=12.5, color=pal["muted"], halign="center",
        ))
        chips = MDBoxLayout(
            size_hint_y=None, height=dp(30), spacing=dp(8),
        )
        chips.add_widget(MDWidget())
        for text, ic in (("Hors ligne", "wifi-off"), ("Privé", "shield-lock"),
                         ("Rapide", "lightning-bolt")):
            pill = MDCard(
                orientation="horizontal",
                size_hint=(None, 1),
                width=dp(20 + len(text) * 7.2 + 22),
                radius=[dp(15)] * 4,
                md_bg_color=pal["surface"],
                elevation=0,
                padding=[dp(10), 0, dp(10), 0],
                spacing=dp(4),
                ripple_behavior=False,
            )
            pill.add_widget(icon(ic, pal["emerald"], size=14,
                                 size_hint=(None, 1), width=dp(16)))
            pill.add_widget(label(
                self.app, text, size=10, color=pal["muted"],
                adaptive=False, size_hint=(1, 1), valign="middle",
            ))
            chips.add_widget(pill)
        chips.add_widget(MDWidget())
        body.add_widget(chips)

    def _build_features(self, body, pal):
        body.add_widget(label(
            self.app, "Tout ce dont vous avez besoin", size=21, bold=True,
            color=pal["text"], halign="center",
        ))
        body.add_widget(label(
            self.app, "Une application complète, simple et 100 % hors ligne.",
            size=11.5, color=pal["muted"], halign="center",
        ))
        for ic, title, subtitle, tint in FEATURES:
            accent = {
                "emerald": pal["emerald"], "blue": pal["blue"],
                "amber": pal["amber"], "navy": pal["navy"],
            }.get(tint, pal["emerald"])
            card = MDCard(
                orientation="horizontal",
                size_hint_y=None,
                height=dp(64),
                padding=[dp(12), dp(9), dp(12), dp(9)],
                spacing=dp(10),
                radius=[dp(16)] * 4,
                md_bg_color=pal["surface"],
                elevation=0,
                ripple_behavior=False,
            )
            card.add_widget(icon_badge(
                ic, accent,
                hex_rgba(accent, 0.26 if pal["is_dark"] else 0.14),
                size=38,
            ))
            col = MDBoxLayout(orientation="vertical", size_hint_x=1, spacing=dp(1))
            col.add_widget(label(
                self.app, title, size=12.5, bold=True, adaptive=False,
                size_hint_y=None, height=dp(19), valign="middle",
            ))
            col.add_widget(label(
                self.app, subtitle, size=10, color=pal["muted"],
                adaptive=False, size_hint_y=None, height=dp(16), valign="middle",
            ))
            card.add_widget(col)
            body.add_widget(card)

    def _build_currency(self, body, pal):
        self.currency_field = None
        body.add_widget(MDWidget(size_hint_y=None, height=dp(8)))
        badge = MDCard(
            orientation="vertical",
            size_hint=(None, None),
            size=(dp(64), dp(64)),
            radius=[dp(32)] * 4,
            md_bg_color=hex_rgba(pal["emerald"], 0.16),
            elevation=0,
            padding=0,
            ripple_behavior=False,
        )
        badge.add_widget(icon("cash-multiple", pal["emerald"], size=30,
                              size_hint=(1, 1)))
        body.add_widget(_centered(badge))
        body.add_widget(label(
            self.app, "Choisissez votre devise", size=21, bold=True,
            color=pal["text"], halign="center",
        ))
        body.add_widget(label(
            self.app,
            "Vous pourrez la modifier à tout moment dans les réglages. "
            "Changer de devise ne convertit pas les montants déjà saisis.",
            size=11.5, color=pal["muted"], halign="center",
        ))
        self.currency_field = SelectorField(
            self.app, "Devise principale", CURRENCY_OPTIONS,
            selected=self.currency, on_change=self._on_currency,
            icon_left="cash",
        )
        body.add_widget(self.currency_field)
        info = MDCard(
            orientation="horizontal",
            size_hint_y=None,
            padding=[dp(12), dp(10), dp(12), dp(10)],
            spacing=dp(8),
            radius=[dp(14)] * 4,
            md_bg_color=pal["surface"],
            elevation=0,
            ripple_behavior=False,
        )
        info.add_widget(icon("shield-lock", pal["emerald"], size=18,
                             size_hint=(None, 1), width=dp(22)))
        info.add_widget(label(
            self.app,
            "Vos données restent uniquement sur cet appareil. Aucun compte, "
            "aucune connexion Internet requise.",
            size=10.5, color=pal["muted"], adaptive=False,
            size_hint_y=1, valign="middle",
        ))
        body.add_widget(info)

    def _on_currency(self, value):
        self.currency = value

    def _next(self):
        self.step = min(self.step + 1, 2)
        self.refresh()

    def _back(self):
        self.step = max(self.step - 1, 0)
        self.refresh()

    def _finish(self):
        try:
            self.app.settings.currency = self.currency
        except ValueError:
            pass
        self.app.finish_onboarding()
