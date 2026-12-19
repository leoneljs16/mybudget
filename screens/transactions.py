"""Écran Transactions : recherche, filtres, liste complète."""

from kivy.clock import Clock
from kivy.metrics import dp, sp

from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.card import MDCard
from kivymd.uix.menu import MDDropdownMenu
from kivymd.uix.scrollview import MDScrollView

from components.cards import empty_state, transaction_row
from components.inputs import amount_filter, segment_control, text_field
from components.theme import hex_rgba, palette
from components.ui import icon, icon_button, label, truncate
from screens.base import BaseScreen, filter_chip
from utils.dates import period_bounds

PERIOD_OPTIONS = [
    ("all", "Tout"),
    ("this_month", "Ce mois"),
    ("last_month", "Mois dern."),
    ("this_year", "Cette année"),
]
MAX_ROWS = 300


class TransactionsScreen(BaseScreen):
    name = "transactions"

    def __init__(self, app, **kwargs):
        super().__init__(app, **kwargs)
        self.query = ""
        self.type_filter = "all"
        self.period_filter = "all"
        self.category_filter_id = None
        self._list_box = None
        self._summary_label = None
        self._net_label = None
        self._search_debounce = None
        self._categories = []
        self._chips_inner = None
        self._category_chip = None
        self._category_chip_label = None
        self._category_chip_icon = None

    def build_ui(self):
        app = self.app
        pal = palette(app)
        if self._search_debounce is not None:
            try:
                Clock.unschedule(self._search_debounce)
            except Exception:
                pass
            self._search_debounce = None
        self._list_box = None
        self._summary_label = None
        self._net_label = None
        self._chips_inner = None
        self._category_chip = None
        self._category_chip_label = None
        self._categories = app.db.list_categories()

        root = MDBoxLayout(orientation="vertical", md_bg_color=pal["bg"])
        root.add_widget(self.make_toolbar(
            "Transactions", back=False,
            actions=[("plus", lambda *a: app.dialogs.add_transaction())],
        ))
        scroll, body = self.scroll_body(pad_top=dp(4))
        root.add_widget(scroll)

        search = text_field(
            app, "Rechercher...", text=self.query, icon_left="magnify",
            height=54,
        )
        search.bind(on_text=self._on_search)
        body.add_widget(search)

        body.add_widget(segment_control(
            app,
            [("all", "Toutes", None), ("income", "Revenus", None),
             ("expense", "Dépenses", None)],
            self.type_filter,
            self._on_type_change,
        ))

        chip_scroll = MDScrollView(
            size_hint_y=None,
            height=dp(38),
            do_scroll_y=False,
            do_scroll_x=True,
            bar_width=0,
        )
        self._chips_inner = MDBoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(38),
            spacing=dp(6),
            adaptive_width=True,
            padding=[0, dp(2), 0, dp(2)],
        )
        chip_scroll.add_widget(self._chips_inner)
        body.add_widget(chip_scroll)
        self._populate_chips(pal)

        summary = MDBoxLayout(size_hint_y=None, height=dp(22), spacing=dp(8))
        self._summary_label = label(
            app, "", size=11, color=pal["muted"], adaptive=False,
            size_hint=(1, 1), valign="middle",
        )
        summary.add_widget(self._summary_label)
        self._net_label = label(
            app, "", size=11, bold=True, color=pal["text"], halign="right",
            adaptive=False, size_hint=(None, 1), width=dp(160), valign="middle",
        )
        summary.add_widget(self._net_label)
        body.add_widget(summary)

        self._list_box = MDBoxLayout(
            orientation="vertical",
            size_hint_y=None,
            adaptive_height=True,
            spacing=dp(8),
        )
        body.add_widget(self._list_box)
        self._refresh_list()
        self.set_root(root)

    # ------------------------------------------------------------------
    def _on_search(self, instance, text):
        self.query = text
        if self._search_debounce is not None:
            try:
                Clock.unschedule(self._search_debounce)
            except Exception:
                pass
        self._search_debounce = Clock.schedule_once(
            lambda dt: self._refresh_list(), 0.25
        )

    def _on_type_change(self, value):
        self.type_filter = value
        self._refresh_list()

    def _on_period_change(self, value):
        self.period_filter = value
        self._populate_chips(palette(self.app))
        self._refresh_list()

    def _populate_chips(self, pal):
        if self._chips_inner is None:
            return
        self._chips_inner.clear_widgets()
        for value, text in PERIOD_OPTIONS:
            self._chips_inner.add_widget(filter_chip(
                self.app, text, self.period_filter == value,
                (lambda v=value: self._on_period_change(v)),
                height=34,
            ))
        self._chips_inner.add_widget(self._make_category_chip(pal))

    def _make_category_chip(self, pal):
        chip = MDCard(
            orientation="horizontal",
            size_hint=(None, None),
            size=(dp(164), dp(34)),
            radius=[dp(17)] * 4,
            md_bg_color=pal["surface"],
            elevation=0,
            padding=[dp(10), 0, dp(8), 0],
            spacing=dp(4),
            ripple_behavior=True,
        )
        self._category_chip = chip
        self._category_chip_icon = icon(
            "filter-variant", pal["muted"], size=15,
            size_hint=(None, 1), width=dp(17),
        )
        chip.add_widget(self._category_chip_icon)
        self._category_chip_label = label(
            self.app, "", size=10.5, color=pal["muted"],
            adaptive=False, size_hint=(1, 1), valign="middle",
        )
        chip.add_widget(self._category_chip_label)
        chip.add_widget(icon("menu-down", pal["muted"], size=17,
                             size_hint=(None, 1), width=dp(18)))
        chip.on_release = lambda *args: self._open_category_menu()
        self._update_category_chip()
        return chip

    def _update_category_chip(self):
        if self._category_chip_label is None:
            return
        pal = palette(self.app)
        current = None
        for cat in self._categories:
            if cat["id"] == self.category_filter_id:
                current = cat
                break
        if current is None:
            self.category_filter_id = None
            self._category_chip_label.text = "Toutes catégories"
            self._category_chip_label.text_color = pal["muted"]
            self._category_chip_icon.text_color = pal["muted"]
        else:
            self._category_chip_label.text = truncate(current["name"], 18)
            self._category_chip_label.text_color = pal["emerald"]
            self._category_chip_icon.text_color = pal["emerald"]

    def _open_category_menu(self):
        pal = palette(self.app)
        items = [{
            "text": "Toutes catégories",
            "leading_icon": "format-list-bulleted",
            "on_release": lambda: self._select_category(None),
        }]
        for cat in self._categories:
            items.append({
                "text": cat["name"],
                "leading_icon": cat.get("icon") or "tag",
                "on_release": (lambda cid=cat["id"]: self._select_category(cid)),
            })
        self._menu = MDDropdownMenu(
            caller=self._category_chip,
            items=items,
            width_mult=4,
            max_height=dp(420),
            background_color=hex_rgba(pal["surface"]),
        )
        self._menu.open()

    def _select_category(self, category_id):
        if getattr(self, "_menu", None) is not None:
            self._menu.dismiss()
            self._menu = None
        self.category_filter_id = category_id
        self._update_category_chip()
        self._refresh_list()

    def _refresh_list(self):
        if self._list_box is None:
            return
        app = self.app
        pal = palette(app)
        start, end, _ps, _pe = period_bounds(self.period_filter)
        try:
            rows = app.db.list_transactions(
                txn_type=None if self.type_filter == "all" else self.type_filter,
                start=start,
                end=end,
                category_id=self.category_filter_id,
                search=self.query.strip() or None,
            )
        except Exception:
            rows = []
        income = sum(int(r["amount_minor"]) for r in rows if r["type"] == "income")
        expense = sum(int(r["amount_minor"]) for r in rows if r["type"] == "expense")
        net = income - expense
        if self._summary_label is not None:
            self._summary_label.text = f"{len(rows)} transaction(s)"
        if self._net_label is not None:
            if rows:
                self._net_label.text = "Net : " + app.fmt(net, show_sign=True)
                self._net_label.text_color = pal["emerald"] if net >= 0 else pal["red"]
            else:
                self._net_label.text = ""
        self._list_box.clear_widgets()
        if not rows:
            self._list_box.add_widget(empty_state(
                app, "receipt-text", "Aucune transaction",
                "Modifiez vos filtres ou ajoutez une nouvelle transaction.",
                action_text="Ajouter",
                on_action=app.dialogs.add_transaction,
                height=dp(198),
            ))
            return
        shown = rows[:MAX_ROWS]
        for txn in shown:
            self._list_box.add_widget(transaction_row(
                app, txn,
                on_release=(lambda t=txn: app.open_transaction_form(
                    tx_type=t["type"], txn_id=t["id"]
                )),
            ))
        if len(rows) > MAX_ROWS:
            self._list_box.add_widget(label(
                app,
                f"Affichage des {MAX_ROWS} transactions les plus récentes "
                f"sur {len(rows)}.",
                size=10, color=pal["muted"], halign="center",
                adaptive=False, size_hint_y=None, height=dp(24),
                valign="middle",
            ))
