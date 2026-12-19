"""Gestion exacte des montants.

Tous les montants sont stockés en unités mineures entières (1/100 d'unité
monétaire). Les calculs financiers n'utilisent jamais de flottants binaires.
"""

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

CURRENCIES = {
    "MGA": {"symbol": "Ar", "decimals": 0, "name": "Ariary malgache"},
    "EUR": {"symbol": "€", "decimals": 2, "name": "Euro"},
    "USD": {"symbol": "$", "decimals": 2, "name": "Dollar américain"},
    "GBP": {"symbol": "£", "decimals": 2, "name": "Livre sterling"},
}

CURRENCY_CODES = list(CURRENCIES.keys())

MASK = "••••••"


def currency_info(currency="MGA"):
    return CURRENCIES.get(currency, CURRENCIES["MGA"])


def _clean_number_text(text):
    s = str(text).strip()
    for token in ("\u00a0", "\u202f", " ", "Ar", "MGA", "€", "$", "£"):
        s = s.replace(token, "")
    return s.strip()


def parse_amount(text, currency="MGA"):
    """Convertit une saisie utilisateur en unités mineures entières.

    Accepte "12 500", "12500,50", "1 250.75", "12,5"...
    Lève ValueError avec un message compréhensible en cas de saisie invalide.
    """
    if text is None:
        raise ValueError("Le montant est obligatoire.")
    if isinstance(text, bool):
        raise ValueError("Montant invalide.")
    if isinstance(text, int):
        raw = str(text)
    elif isinstance(text, (float, Decimal)):
        raw = str(text)
    else:
        raw = _clean_number_text(text)

    if not raw:
        raise ValueError("Le montant est obligatoire.")

    if "," in raw and "." in raw:
        if raw.rfind(",") > raw.rfind("."):
            # format français : 1.234,56
            raw = raw.replace(".", "").replace(",", ".")
        else:
            # format anglais : 1,234.56
            raw = raw.replace(",", "")
    elif "," in raw:
        if raw.count(",") > 1:
            raw = raw.replace(",", "")
        else:
            raw = raw.replace(",", ".")
    elif "." in raw:
        if raw.count(".") > 1:
            raw = raw.replace(".", "")
        elif len(raw.rsplit(".", 1)[1]) == 3 and 1 <= len(raw.split(".")[0]) <= 3:
            # « 12.500 » : séparateur de milliers (usage courant à Madagascar)
            raw = raw.replace(".", "")

    raw = raw.replace(" ", "").replace("'", "")
    try:
        value = Decimal(raw)
    except (InvalidOperation, ValueError):
        raise ValueError("Montant invalide. Exemple : 12 500 ou 1250,50")

    if not value.is_finite():
        raise ValueError("Montant invalide.")
    if value <= 0:
        raise ValueError("Le montant doit être supérieur à zéro.")
    if value > Decimal("999999999999"):
        raise ValueError("Le montant est trop élevé.")

    info = currency_info(currency)
    quantum = Decimal(1).scaleb(-info["decimals"])
    value = value.quantize(quantum, rounding=ROUND_HALF_UP)
    if value <= 0:
        raise ValueError("Le montant doit être supérieur à zéro.")
    return int((value * 100).to_integral_value(rounding=ROUND_HALF_UP))


def units_to_decimal(minor, currency="MGA"):
    info = currency_info(currency)
    value = (Decimal(int(minor)) / Decimal(100)).quantize(
        Decimal(1).scaleb(-info["decimals"]), rounding=ROUND_HALF_UP
    )
    return value


def format_amount(minor, currency="MGA", masked=False, with_symbol=True,
                  show_sign=False):
    """Formate un montant en unités mineures pour l'affichage français."""
    if masked:
        return MASK
    info = currency_info(currency)
    decimals = info["decimals"]
    value = units_to_decimal(minor, currency)
    negative = value < 0
    abs_value = abs(value)
    text = f"{abs_value:,.{decimals}f}"
    text = text.replace(",", "\u202f").replace(".", ",")
    sign = "-" if negative else ("+" if show_sign and value > 0 else "")
    if with_symbol:
        return f"{sign}{text}\u202f{info['symbol']}"
    return f"{sign}{text}"


def format_number(value, decimals=0):
    text = f"{float(value):,.{decimals}f}"
    return text.replace(",", "\u202f").replace(".", ",")


def format_percent(value, decimals=0):
    if value is None:
        return "—"
    text = f"{float(value):.{decimals}f}"
    if decimals:
        text = text.replace(".", ",")
    return f"{text}\u202f%"


def percent(part, total):
    if not total:
        return 0.0
    return (float(part) / float(total)) * 100.0


def variation(current, previous):
    """Variation en pourcentage, ou None si non calculable."""
    if previous:
        return ((float(current) - float(previous)) / abs(float(previous))) * 100.0
    if current:
        return None
    return 0.0
