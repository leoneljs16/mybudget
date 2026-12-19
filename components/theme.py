"""Identité visuelle de MyBudget : palette claire/sombre et couleurs."""

from kivy.utils import get_color_from_hex

NAVY = "#0B1B3A"
NAVY_LIGHT = "#16305C"
EMERALD = "#00A86B"
EMERALD_BRIGHT = "#10B981"
EMERALD_SOFT = "#E6F7EF"
RED = "#E5484D"
RED_SOFT = "#FDECEC"
AMBER = "#F5A524"
AMBER_SOFT = "#FEF3E2"
BLUE = "#3B82F6"
BLUE_SOFT = "#E8F1FE"
WHITE = "#FFFFFF"

CURRENCY_SYMBOLS = {"MGA": "Ar", "EUR": "€", "USD": "$", "GBP": "£"}


def hex_rgba(value, alpha=1.0):
    if isinstance(value, (list, tuple)):
        color = list(value)
        if len(color) == 3:
            color.append(1.0)
    else:
        color = list(get_color_from_hex(value))
        if len(color) == 3:
            color.append(1.0)
    color[3] = alpha
    return color


def palette(app):
    dark = app.theme_cls.theme_style == "Dark"
    if dark:
        return {
            "is_dark": True,
            "bg": "#0A1222",
            "surface": "#121D31",
            "surface_alt": "#1B2942",
            "surface_high": "#223353",
            "text": "#F4F7FB",
            "muted": "#93A4BE",
            "border": "#24344F",
            "navy": "#12264D",
            "emerald": "#10B981",
            "emerald_soft": "#123B33",
            "red": "#F26B6F",
            "red_soft": "#3A1E24",
            "amber": "#F7B84B",
            "amber_soft": "#3A2C16",
            "blue": "#60A5FA",
            "blue_soft": "#1B2E4F",
            "chip_text": "#D7E1F0",
        }
    return {
        "is_dark": False,
        "bg": "#F4F6FA",
        "surface": "#FFFFFF",
        "surface_alt": "#EDF1F7",
        "surface_high": "#E2E8F0",
        "text": "#0B1B3A",
        "muted": "#68768C",
        "border": "#E2E8F0",
        "navy": "#0B1B3A",
        "emerald": "#00A86B",
        "emerald_soft": "#E6F7EF",
        "red": "#E5484D",
        "red_soft": "#FDECEC",
        "amber": "#D98B0A",
        "amber_soft": "#FEF3E2",
        "blue": "#3B82F6",
        "blue_soft": "#E8F1FE",
        "chip_text": "#334155",
    }


def soft_color(pal, key):
    palette_map = {
        "emerald": pal["emerald_soft"],
        "red": pal["red_soft"],
        "amber": pal["amber_soft"],
        "blue": pal["blue_soft"],
        "navy": pal["surface_alt"],
        "muted": pal["surface_alt"],
    }
    return palette_map.get(key, pal["surface_alt"])


def level_color(pal, level):
    return {
        "ok": pal["emerald"],
        "warning": pal["amber"],
        "danger": "#F97316",
        "over": pal["red"],
    }.get(level, pal["emerald"])


def level_soft(pal, level):
    return {
        "ok": pal["emerald_soft"],
        "warning": pal["amber_soft"],
        "danger": pal["amber_soft"],
        "over": pal["red_soft"],
    }.get(level, pal["emerald_soft"])
