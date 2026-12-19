"""Écran Dépenses."""

from screens.income import FlowScreen


class ExpensesScreen(FlowScreen):
    name = "expenses"
    txn_type = "expense"
    screen_title = "Dépenses"
    total_title = "Total des dépenses"
    accent_key = "red"
    empty_title = "Aucune dépense ce mois"
    empty_subtitle = "Ajoutez vos achats et charges pour suivre votre budget."
    add_label = "Ajouter une dépense"
