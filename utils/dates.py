"""Utilitaires de dates (calendrier grégorien, semaines commençant lundi)."""

import calendar
from datetime import date, datetime, timedelta

MONTHS_FR = [
    "janvier", "février", "mars", "avril", "mai", "juin",
    "juillet", "août", "septembre", "octobre", "novembre", "décembre",
]
MONTHS_SHORT_FR = [
    "janv.", "févr.", "mars", "avr.", "mai", "juin",
    "juil.", "août", "sept.", "oct.", "nov.", "déc.",
]
DAYS_FR = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
DAYS_SHORT_FR = ["Lun", "Mar", "Mer", "Jeu", "Ven", "Sam", "Dim"]


def today():
    return date.today()


def today_iso():
    return date.today().isoformat()


def now_iso():
    return datetime.now().isoformat(timespec="seconds")


def parse_date(value):
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    if isinstance(value, datetime):
        return value.date()
    return date.fromisoformat(str(value)[:10])


def to_iso(value):
    if value in (None, ""):
        return ""
    return parse_date(value).isoformat()


def month_bounds(year, month):
    year, month = int(year), int(month)
    first = date(year, month, 1)
    last_day = calendar.monthrange(year, month)[1]
    last = date(year, month, last_day)
    return first.isoformat(), last.isoformat()


def month_of(day):
    d = parse_date(day)
    return d.year, d.month


def add_months(day, months):
    """Ajoute des mois en ramenant le jour au dernier jour du mois cible."""
    d = parse_date(day)
    total = (d.year * 12 + (d.month - 1)) + int(months)
    year, month = divmod(total, 12)
    month += 1
    day_num = min(d.day, calendar.monthrange(year, month)[1])
    return date(year, month, day_num)


def add_days(day, days):
    return parse_date(day) + timedelta(days=int(days))


def advance_recurring(day, frequency, count=1, anchor=None):
    """Calcule l'occurrence suivante d'une récurrence.

    ``anchor`` (date de début) permet de conserver le jour d'origine pour les
    récurrences mensuelles/annuelles (ex. le 31 de chaque mois, ramené au
    dernier jour des mois plus courts).
    """
    d = parse_date(day)
    if frequency == "daily":
        return d + timedelta(days=count)
    if frequency == "weekly":
        return d + timedelta(days=7 * count)
    if frequency == "monthly":
        base = parse_date(anchor) if anchor else d
        total = d.year * 12 + (d.month - 1) + int(count)
        year, month = divmod(total, 12)
        month += 1
        day_num = min(base.day, calendar.monthrange(year, month)[1])
        return date(year, month, day_num)
    if frequency == "yearly":
        base = parse_date(anchor) if anchor else d
        year = d.year + int(count)
        month = base.month
        day_num = min(base.day, calendar.monthrange(year, month)[1])
        return date(year, month, day_num)
    raise ValueError("Fréquence inconnue : %s" % frequency)


def month_label(year, month, short=False):
    names = MONTHS_SHORT_FR if short else MONTHS_FR
    text = f"{names[int(month) - 1]} {int(year)}"
    return text[:1].upper() + text[1:]


def date_label(value, short=True):
    if not value:
        return ""
    d = parse_date(value)
    months = MONTHS_SHORT_FR if short else MONTHS_FR
    return f"{d.day} {months[d.month - 1]} {d.year}"


def day_month_label(value):
    d = parse_date(value)
    return f"{d.day} {MONTHS_SHORT_FR[d.month - 1]}"


def weekday_label(value, short=True):
    d = parse_date(value)
    return DAYS_SHORT_FR[d.weekday()] if short else DAYS_FR[d.weekday()].capitalize()


def relative_date_label(value, reference=None):
    d = parse_date(value)
    ref = parse_date(reference) if reference else date.today()
    delta = (d - ref).days
    if delta == 0:
        return "Aujourd'hui"
    if delta == -1:
        return "Hier"
    if delta == 1:
        return "Demain"
    if 0 < delta <= 7:
        return f"Dans {delta} jours"
    if -7 <= delta < 0:
        return f"Il y a {abs(delta)} jours"
    return date_label(d)


def days_in_month(year, month):
    return calendar.monthrange(int(year), int(month))[1]


def month_calendar_weeks(year, month, first_weekday=0):
    """Retourne les semaines du mois sous forme de listes de jours ou None."""
    cal = calendar.Calendar(firstweekday=first_weekday)
    return cal.monthdatescalendar(int(year), int(month))


def previous_month(year, month):
    first = date(int(year), int(month), 1) - timedelta(days=1)
    return first.year, first.month


def next_month(year, month):
    last = date(int(year), int(month), days_in_month(year, month)) + timedelta(days=1)
    return last.year, last.month


def period_bounds(period, today_value=None):
    """Renvoie (start_iso, end_iso, prev_start, prev_end) pour une période."""
    ref = parse_date(today_value) if today_value else date.today()
    y, m = ref.year, ref.month
    if period == "this_month":
        start, end = date(y, m, 1), date(y, m, days_in_month(y, m))
        py, pm = previous_month(y, m)
        return (start.isoformat(), end.isoformat(),
                date(py, pm, 1).isoformat(),
                date(py, pm, days_in_month(py, pm)).isoformat())
    if period == "last_month":
        py, pm = previous_month(y, m)
        start, end = date(py, pm, 1), date(py, pm, days_in_month(py, pm))
        ppy, ppm = previous_month(py, pm)
        return (start.isoformat(), end.isoformat(),
                date(ppy, ppm, 1).isoformat(),
                date(ppy, ppm, days_in_month(ppy, ppm)).isoformat())
    if period == "3_months":
        start = add_months(date(y, m, 1), -2)
        end = date(y, m, days_in_month(y, m))
        prev_end = start - timedelta(days=1)
        prev_start = add_months(date(prev_end.year, prev_end.month, 1), -2)
        return (start.isoformat(), end.isoformat(),
                prev_start.isoformat(), prev_end.isoformat())
    if period == "this_year":
        start, end = date(y, 1, 1), date(y, 12, 31)
        return (start.isoformat(), end.isoformat(),
                date(y - 1, 1, 1).isoformat(), date(y - 1, 12, 31).isoformat())
    if period == "all":
        return (None, None, None, None)
    raise ValueError("Période inconnue : %s" % period)


def working_days_elapsed(year, month, today_value=None):
    ref = parse_date(today_value) if today_value else date.today()
    if ref.year == int(year) and ref.month == int(month):
        return max(ref.day, 1)
    return days_in_month(year, month)


def last_n_months(year, month, n):
    """Liste [(year, month), ...] des n derniers mois, du plus ancien au plus récent."""
    result = []
    y, m = int(year), int(month)
    for _ in range(int(n)):
        result.append((y, m))
        y, m = previous_month(y, m)
    return list(reversed(result))
