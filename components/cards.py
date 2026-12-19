"""Cartes et blocs visuels réutilisés par les écrans."""

from kivy.metrics import dp, sp

from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.card import MDCard
from kivymd.uix.label import MDLabel

from components.theme import (
    NAVY,
    hex_rgba,
    level_color,
    level_soft,
    palette,
)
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
from utils.dates import date_label, day_month_label, parse_date


def _tint_soft(color_hex, pal, alpha=None):
    if alpha is None:
        alpha = 0.3 if pal["is_dark"] else 0.14
    return hex_rgba(color_hex, alpha)


def section_header(app, title, action_text=None, on_action=None,
                   icon_name=None, **kwargs):
    pal = palette(app)
    row = MDBoxLayout(
        orientation="horizontal",
        size_hint_y=None,
        height=dp(34),
        spacing=dp(6),
        **kwargs,
    )
    if icon_name:
        row.add_widget(icon(icon_name, pal["emerald"], size=18,
                            size_hint=(None, 1), width=dp(22)))
    row.add_widget(label(
        app, title, size=14.5, bold=True, color=pal["text"],
        adaptive=False, size_hint_y=1, valign="middle", size_hint_x=1,
    ))
    if action_text and on_action:
        btn = secondary_button(app, action_text, on_action, color=pal["emerald"])
        btn.size_hint = (None, 1)
        btn.width = dp(max(64, 26 + len(action_text) * 6.6))
        btn.font_size = sp(12)
        row.add_widget(btn)
    return row


def hero_card(app, state, on_toggle_mask=None):
    """Grande carte de solde (fond bleu nuit)."""
    pal = palette(app)
    white = "#FFFFFF"
    soft_white = "#C7D5EA"
    navy_bg = "#12264D" if pal["is_dark"] else NAVY
    card = MDCard(
        orientation="vertical",
        size_hint_y=None,
        height=dp(184),
        padding=[dp(18), dp(14), dp(14), dp(14)],
        spacing=dp(6),
        radius=[dp(22)] * 4,
        md_bg_color=navy_bg,
        elevation=0,
    )
    top = MDBoxLayout(size_hint_y=None, height=dp(30), spacing=dp(6))
    top.add_widget(label(
        app, "Solde disponible", size=12.5, bold=True, color=soft_white,
        adaptive=False, size_hint_y=1, valign="middle", size_hint_x=1,
    ))
    currency = app.settings.currency
    code = MDCard(
        size_hint=(None, None),
        size=(dp(48), dp(24)),
        radius=[dp(12)] * 4,
        md_bg_color=(1, 1, 1, 0.14),
        elevation=0,
        padding=0,
        ripple_behavior=False,
    )
    code.add_widget(label(
        app, currency, size=10, bold=True, color=white, halign="center",
        adaptive=False, size_hint=(1, 1), valign="middle",
    ))
    top.add_widget(code)
    if on_toggle_mask is not None:
        top.add_widget(icon_button(
            "eye-off" if app.settings.masked else "eye",
            on_toggle_mask, soft_white, size=19,
        ))
    card.add_widget(top)

    card.add_widget(label(
        app, app.fmt(state.get("balance_minor", 0)), size=27, bold=True,
        color=white, adaptive=False, size_hint_y=None, height=dp(46),
        valign="middle",
    ))
    card.add_widget(MDBoxLayout(
        size_hint_y=None, height=dp(1), md_bg_color=(1, 1, 1, 0.14)
    ))

    stats = MDBoxLayout(size_hint_y=None, height=dp(46), spacing=dp(8))
    entries = [
        ("Revenus", state.get("income_minor", 0), "#34D399", "+"),
        ("Dépenses", -int(state.get("expense_minor", 0)), "#F87171", ""),
        ("Épargne nette", state.get("savings_minor", 0), "#93C5FD", ""),
    ]
    for title, amount, accent, sign in entries:
        col = MDBoxLayout(orientation="vertical", size_hint_x=1, spacing=dp(1))
        row = MDBoxLayout(size_hint_y=None, height=dp(15), spacing=dp(3))
        dot = MDLabel(
            text="●", font_size=sp(9), theme_text_color="Custom",
            text_color=accent, size_hint=(None, 1), width=dp(10),
            halign="center", valign="middle",
        )
        row.add_widget(dot)
        row.add_widget(label(
            app, title, size=9.5, color=soft_white, adaptive=False,
            size_hint=(1, 1), valign="middle",
        ))
        col.add_widget(row)
        value = app.fmt(amount, show_sign=(sign == "+" and amount > 0))
        col.add_widget(label(
            app, value, size=11.5, bold=True, color=white, adaptive=False,
            size_hint_y=None, height=dp(20), valign="middle",
        ))
        stats.add_widget(col)
    card.add_widget(stats)
    return card


def stat_tile(app, title, value_text, icon_name, tint, subtitle=None,
              on_release=None, height=None):
    pal = palette(app)
    accent = {
        "emerald": pal["emerald"],
        "red": pal["red"],
        "amber": pal["amber"],
        "blue": pal["blue"],
        "navy": pal["navy"],
    }.get(tint, pal["emerald"])
    h = height or (dp(78) if not subtitle else dp(92))
    tile = MDCard(
        orientation="horizontal",
        size_hint_y=None,
        height=h,
        padding=[dp(12), dp(10), dp(12), dp(10)],
        spacing=dp(10),
        radius=[dp(18)] * 4,
        md_bg_color=pal["surface"],
        elevation=0,
        ripple_behavior=on_release is not None,
    )
    if on_release is not None:
        tile.on_release = lambda *args: on_release()
    tile.add_widget(icon_badge(
        icon_name, accent, _tint_soft(accent, pal, 0.24 if pal["is_dark"] else 0.16),
        size=36,
    ))
    body = MDBoxLayout(orientation="vertical", size_hint_x=1, spacing=dp(1))
    body.add_widget(label(
        app, title, size=10.5, color=pal["muted"], adaptive=False,
        size_hint_y=None, height=dp(16), valign="middle", max_chars=22,
    ))
    body.add_widget(label(
        app, value_text, size=14, bold=True, color=pal["text"],
        adaptive=False, size_hint_y=None, height=dp(24), valign="middle",
        max_chars=20,
    ))
    if subtitle:
        body.add_widget(label(
            app, subtitle, size=9.5, color=pal["muted"], adaptive=False,
            size_hint_y=None, height=dp(15), valign="middle", max_chars=26,
        ))
    tile.add_widget(body)
    return tile


def transaction_row(app, txn, on_release=None):
    pal = palette(app)
    cat_color = txn.get("category_color") or pal["emerald"]
    is_income = txn.get("type") == "income"
    row = MDCard(
        orientation="horizontal",
        size_hint_y=None,
        height=dp(66),
        padding=[dp(12), dp(8), dp(12), dp(8)],
        spacing=dp(10),
        radius=[dp(16)] * 4,
        md_bg_color=pal["surface"],
        elevation=0,
        ripple_behavior=on_release is not None,
    )
    if on_release is not None:
        row.on_release = lambda *args: on_release()
    row.add_widget(icon_badge(
        txn.get("category_icon") or "receipt-text", cat_color,
        _tint_soft(cat_color, pal), size=40,
    ))
    middle = MDBoxLayout(orientation="vertical", size_hint_x=1, spacing=dp(2))
    line = MDBoxLayout(size_hint_y=None, height=dp(19), spacing=dp(4))
    line.add_widget(label(
        app, txn.get("category_name") or "Sans catégorie", size=13, bold=True,
        color=pal["text"], adaptive=False, size_hint=(1, 1), valign="middle",
        max_chars=22,
    ))
    if txn.get("recurring_id"):
        line.add_widget(icon(
            "repeat", pal["muted"], size=13, size_hint=(None, 1), width=dp(15),
        ))
    middle.add_widget(line)
    desc = txn.get("description") or ""
    payment = txn.get("payment_method") or ""
    sub = desc if desc else payment
    middle.add_widget(label(
        app, sub or "—", size=10.5, color=pal["muted"], adaptive=False,
        size_hint_y=None, height=dp(17), valign="middle", max_chars=28,
    ))
    row.add_widget(middle)

    right = MDBoxLayout(orientation="vertical", size_hint=(None, 1),
                        width=dp(112), spacing=dp(2))
    amount_minor = int(txn.get("amount_minor", 0) or 0)
    signed = amount_minor if is_income else -amount_minor
    right.add_widget(label(
        app, app.fmt(signed, show_sign=True), size=12.5, bold=True,
        color=pal["emerald"] if is_income else pal["text"], halign="right",
        adaptive=False, size_hint_y=None, height=dp(20), valign="middle",
        max_chars=15,
    ))
    date_iso = txn.get("date")
    if date_iso:
        d = parse_date(date_iso)
        from datetime import date as _date
        date_text = day_month_label(d) if d.year == _date.today().year else date_label(d)
    else:
        date_text = ""
    right.add_widget(label(
        app, date_text, size=9.5, color=pal["muted"], halign="right",
        adaptive=False, size_hint_y=None, height=dp(16), valign="middle",
    ))
    row.add_widget(right)
    return row


def budget_card(app, item, on_release=None):
    pal = palette(app)
    level = item.get("level") or "ok"
    accent = level_color(pal, level)
    cat_color = item.get("category_color") or pal["emerald"]
    card = MDCard(
        orientation="vertical",
        size_hint_y=None,
        height=dp(102),
        padding=[dp(14), dp(11), dp(14), dp(11)],
        spacing=dp(5),
        radius=[dp(18)] * 4,
        md_bg_color=pal["surface"],
        elevation=0,
        ripple_behavior=on_release is not None,
    )
    if on_release is not None:
        card.on_release = lambda *args: on_release()
    header = MDBoxLayout(size_hint_y=None, height=dp(32), spacing=dp(8))
    header.add_widget(icon_badge(
        item.get("category_icon") or "chart-donut", cat_color,
        _tint_soft(cat_color, pal), size=32,
    ))
    header.add_widget(label(
        app, item.get("category_name") or "", size=13, bold=True,
        adaptive=False, size_hint=(1, 1), valign="middle", max_chars=22,
    ))
    header.add_widget(chip(
        app, f"{float(item.get('percent', 0)):.0f} %", fg=accent,
        bg=level_soft(pal, level), size=10,
    ))
    card.add_widget(header)
    card.add_widget(progress_bar(app, min(float(item.get("percent", 0)), 100),
                                 color=accent, height=8))
    footer = MDBoxLayout(size_hint_y=None, height=dp(16), spacing=dp(6))
    spent = int(item.get("spent_minor", 0) or 0)
    limit = int(item.get("limit_minor", 0) or 0)
    remaining = int(item.get("remaining_minor", 0) or 0)
    footer.add_widget(label(
        app, f"{app.fmt(spent)} / {app.fmt(limit)}", size=9.5,
        color=pal["muted"], adaptive=False, size_hint=(1, 1), valign="middle",
    ))
    if remaining >= 0:
        remain_text = "Reste " + app.fmt(remaining)
        remain_color = pal["muted"]
    else:
        remain_text = "Dépassement " + app.fmt(-remaining)
        remain_color = pal["red"]
    footer.add_widget(label(
        app, remain_text, size=9.5, bold=remaining < 0, color=remain_color,
        halign="right", adaptive=False, size_hint_y=1, valign="middle",
    ))
    card.add_widget(footer)
    return card


GOAL_STATE_META = {
    "active": ("En cours", "blue"),
    "soon": ("Bientôt", "amber"),
    "late": ("En retard", "red"),
    "reached": ("Atteint", "emerald"),
}

DEBT_STATE_META = {
    "open": ("En cours", "blue"),
    "soon": ("Échéance proche", "amber"),
    "overdue": ("En retard", "red"),
    "settled": ("Réglée", "emerald"),
}


def goal_card(app, goal, on_release=None):
    pal = palette(app)
    state = goal.get("state") or "active"
    state_text, tint = GOAL_STATE_META.get(state, ("En cours", "blue"))
    accent = {
        "blue": pal["blue"], "amber": pal["amber"],
        "red": pal["red"], "emerald": pal["emerald"],
    }[tint]
    has_deadline = bool(goal.get("deadline"))
    height = dp(118) if has_deadline else dp(98)
    card = MDCard(
        orientation="vertical",
        size_hint_y=None,
        height=height,
        padding=[dp(14), dp(11), dp(14), dp(11)],
        spacing=dp(4),
        radius=[dp(18)] * 4,
        md_bg_color=pal["surface"],
        elevation=0,
        ripple_behavior=on_release is not None,
    )
    if on_release is not None:
        card.on_release = lambda *args: on_release()
    header = MDBoxLayout(size_hint_y=None, height=dp(34), spacing=dp(8))
    header.add_widget(icon_badge(
        "flag-checkered" if state == "reached" else "piggy-bank",
        accent, _tint_soft(accent, pal), size=34,
    ))
    header.add_widget(label(
        app, goal.get("name") or "", size=13, bold=True, adaptive=False,
        size_hint=(1, 1), valign="middle", max_chars=20,
    ))
    header.add_widget(chip(
        app, state_text, fg=accent,
        bg=_tint_soft(accent, pal, 0.24 if pal["is_dark"] else 0.14), size=9.5,
    ))
    card.add_widget(header)
    progress = max(0.0, min(float(goal.get("progress", 0) or 0), 100.0))
    card.add_widget(progress_bar(app, progress, color=accent, height=8))
    amounts = MDBoxLayout(size_hint_y=None, height=dp(16), spacing=dp(6))
    saved = int(goal.get("saved_minor", 0) or 0)
    target = int(goal.get("target_minor", 0) or 0)
    amounts.add_widget(label(
        app, f"{app.fmt(saved)} / {app.fmt(target)}", size=9.5,
        color=pal["muted"], adaptive=False, size_hint=(1, 1), valign="middle",
    ))
    amounts.add_widget(label(
        app, f"{progress:.0f} %".replace(".", ","), size=10, bold=True,
        color=accent, halign="right", adaptive=False, size_hint_y=1,
        valign="middle",
    ))
    card.add_widget(amounts)
    if has_deadline:
        card.add_widget(label(
            app, "Échéance : " + date_label(goal["deadline"]), size=9.5,
            color=pal["muted"], adaptive=False, size_hint_y=None, height=dp(14),
            valign="middle",
        ))
    return card


def debt_card(app, debt, on_release=None):
    pal = palette(app)
    state = debt.get("state") or "open"
    state_text, tint = DEBT_STATE_META.get(state, ("En cours", "blue"))
    accent = {
        "blue": pal["blue"], "amber": pal["amber"],
        "red": pal["red"], "emerald": pal["emerald"],
    }[tint]
    payable = debt.get("direction") == "payable"
    direction_color = pal["amber"] if payable else pal["blue"]
    direction_text = "À rembourser" if payable else "À encaisser"
    card = MDCard(
        orientation="vertical",
        size_hint_y=None,
        height=dp(108),
        padding=[dp(14), dp(10), dp(14), dp(10)],
        spacing=dp(5),
        radius=[dp(18)] * 4,
        md_bg_color=pal["surface"],
        elevation=0,
        ripple_behavior=on_release is not None,
    )
    if on_release is not None:
        card.on_release = lambda *args: on_release()
    header = MDBoxLayout(size_hint_y=None, height=dp(40), spacing=dp(10))
    header.add_widget(icon_badge(
        "arrow-top-right" if payable else "arrow-bottom-left",
        direction_color, _tint_soft(direction_color, pal), size=36,
    ))
    middle = MDBoxLayout(orientation="vertical", size_hint_x=1, spacing=dp(0))
    middle.add_widget(label(
        app, debt.get("counterparty") or "", size=13, bold=True,
        adaptive=False, size_hint_y=None, height=dp(19), valign="middle",
        max_chars=20,
    ))
    due = debt.get("due_date")
    sub = f"{direction_text} · {date_label(due)}" if due else direction_text
    middle.add_widget(label(
        app, sub, size=9.5, color=pal["muted"], adaptive=False,
        size_hint_y=None, height=dp(16), valign="middle", max_chars=30,
    ))
    header.add_widget(middle)
    right = MDBoxLayout(orientation="vertical", size_hint=(None, 1),
                        width=dp(106), spacing=dp(0))
    remaining = int(debt.get("remaining_minor", 0) or 0)
    right.add_widget(label(
        app, app.fmt(remaining), size=12.5, bold=True,
        color=pal["text"] if state != "settled" else pal["muted"],
        halign="right", adaptive=False, size_hint_y=None, height=dp(19),
        valign="middle", max_chars=15,
    ))
    right.add_widget(label(
        app, state_text, size=9.5, bold=True, color=accent, halign="right",
        adaptive=False, size_hint_y=None, height=15, valign="middle",
    ))
    header.add_widget(right)
    card.add_widget(header)
    progress = max(0.0, min(float(debt.get("progress", 0) or 0), 100.0))
    card.add_widget(progress_bar(app, progress, color=accent, height=7))
    footer = MDBoxLayout(size_hint_y=None, height=dp(15), spacing=dp(6))
    paid = int(debt.get("paid_minor", 0) or 0)
    principal = int(debt.get("principal_minor", 0) or 0)
    footer.add_widget(label(
        app, f"Réglé : {app.fmt(paid)} / {app.fmt(principal)}", size=9.5,
        color=pal["muted"], adaptive=False, size_hint=(1, 1), valign="middle",
    ))
    return card


def empty_state(app, icon_name, title, subtitle=None, action_text=None,
                on_action=None, height=dp(230)):
    pal = palette(app)
    box = MDBoxLayout(
        orientation="vertical",
        size_hint_y=None,
        height=height,
        padding=[dp(24), dp(24), dp(24), dp(16)],
        spacing=dp(8),
    )
    box.add_widget(icon(icon_name, pal["muted"], size=46,
                        size_hint_y=None, height=dp(56), opacity=0.8))
    box.add_widget(label(
        app, title, size=14.5, bold=True, color=pal["text"], halign="center",
        adaptive=False, size_hint_y=None, height=dp(24), valign="middle",
    ))
    if subtitle:
        box.add_widget(label(
            app, subtitle, size=11.5, color=pal["muted"], halign="center",
            adaptive=False, size_hint_y=None, height=dp(40), valign="middle",
        ))
    if action_text and on_action:
        row = MDBoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))
        row.add_widget(MDBoxLayout())
        btn = primary_button(app, action_text, on_action, height=44)
        btn.size_hint = (None, None)
        btn.width = dp(190)
        row.add_widget(btn)
        row.add_widget(MDBoxLayout())
        box.add_widget(row)
    return box


def info_banner(app, text, tone="blue", icon_name="information"):
    pal = palette(app)
    accent = {
        "blue": pal["blue"], "amber": pal["amber"],
        "red": pal["red"], "emerald": pal["emerald"],
    }.get(tone, pal["blue"])
    bg = _tint_soft(accent, pal, 0.16 if pal["is_dark"] else 0.10)
    lines = max(1, int((len(str(text)) + 54) // 55))
    height = dp(20 + lines * 15)
    card = MDCard(
        orientation="horizontal",
        size_hint_y=None,
        height=height,
        padding=[dp(12), dp(8), dp(12), dp(8)],
        spacing=dp(8),
        radius=[dp(14)] * 4,
        md_bg_color=bg,
        elevation=0,
    )
    card.add_widget(icon(icon_name, accent, size=18,
                         size_hint=(None, 1), width=dp(22)))
    card.add_widget(label(app, text, size=10.5, color=pal["text"],
                          adaptive=False, size_hint_y=1, valign="middle"))
    return card
