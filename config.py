"""Configuration globale de MyBudget."""

APP_NAME = "MyBudget"
APP_TAGLINE = "Maîtrisez votre argent, simplement."
APP_VERSION = "1.0.0"
DB_FILENAME = "mybudget.db"
BACKUP_PREFIX = "mybudget_backup"

DEFAULT_CURRENCY = "MGA"

PAYMENT_METHODS = [
    "Espèces",
    "Mobile Money",
    "Virement bancaire",
    "Carte bancaire",
    "Chèque",
    "Autre",
]

RECURRING_FREQUENCIES = [
    ("daily", "Quotidienne"),
    ("weekly", "Hebdomadaire"),
    ("monthly", "Mensuelle"),
    ("yearly", "Annuelle"),
]

DEBT_DIRECTIONS = [
    ("payable", "Dette (je dois)"),
    ("receivable", "Créance (on me doit)"),
]

# Catégories par défaut : (nom, icône Material Design, couleur)
DEFAULT_INCOME_CATEGORIES = [
    ("Salaire", "briefcase", "#2563EB"),
    ("Activités commerciales", "store", "#0EA5E9"),
    ("Enseignement", "school", "#8B5CF6"),
    ("Freelance", "laptop", "#14B8A6"),
    ("Investissements", "chart-line", "#F59E0B"),
    ("Cadeaux", "gift", "#EC4899"),
    ("Autres revenus", "dots-horizontal-circle", "#64748B"),
]

DEFAULT_EXPENSE_CATEGORIES = [
    ("Alimentation", "food", "#F97316"),
    ("Transport", "bus", "#3B82F6"),
    ("Logement", "home-city", "#6366F1"),
    ("Électricité et eau", "lightning-bolt", "#EAB308"),
    ("Internet et téléphone", "wifi", "#06B6D4"),
    ("Santé", "medical-bag", "#EF4444"),
    ("Éducation", "school", "#8B5CF6"),
    ("Vêtements", "tshirt-crew", "#EC4899"),
    ("Loisirs", "gamepad-variant", "#A855F7"),
    ("Famille", "account-group", "#14B8A6"),
    ("Abonnements", "television", "#64748B"),
    ("Autres", "dots-horizontal-circle", "#94A3B8"),
]

DEFAULT_SETTINGS = {
    "currency": DEFAULT_CURRENCY,
    "theme": "light",
    "onboarding_done": "0",
    "pin_hash": "",
    "auto_lock_minutes": "5",
    "masked": "0",
    "notifications_enabled": "1",
    "notif_budget": "1",
    "notif_debt": "1",
    "notif_savings": "1",
    "notif_reminder": "1",
    "last_backup_at": "",
    "first_day_of_week": "1",
}

BUDGET_ALERT_THRESHOLDS = (70, 90, 100)
