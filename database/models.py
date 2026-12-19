"""Modèles de données de MyBudget (représentations typées)."""

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Category:
    id: int
    name: str
    type: str
    icon: str = "tag"
    color: str = "#64748B"
    is_default: bool = True


@dataclass
class Transaction:
    id: Optional[int]
    type: str
    amount_minor: int
    date: str
    category_id: int
    description: str = ""
    payment_method: str = "Espèces"
    note: str = ""
    recurring_id: Optional[int] = None
    occurrence_key: Optional[str] = None
    category_name: str = ""
    category_icon: str = "tag"
    category_color: str = "#64748B"
    created_at: str = ""
    updated_at: str = ""


@dataclass
class Budget:
    id: Optional[int]
    year: int
    month: int
    category_id: int
    limit_minor: int
    category_name: str = ""
    category_icon: str = "tag"
    category_color: str = "#64748B"


@dataclass
class SavingsGoal:
    id: Optional[int]
    name: str
    target_minor: int
    deadline: Optional[str] = None
    note: str = ""
    archived: bool = False
    saved_minor: int = 0
    progress: float = 0.0


@dataclass
class SavingsTransaction:
    id: Optional[int]
    goal_id: int
    amount_minor: int
    date: str
    note: str = ""
    goal_name: str = ""


@dataclass
class Debt:
    id: Optional[int]
    direction: str
    counterparty: str
    principal_minor: int
    due_date: str
    status: str = "open"
    note: str = ""
    paid_minor: int = 0
    remaining_minor: int = 0


@dataclass
class DebtPayment:
    id: Optional[int]
    debt_id: int
    amount_minor: int
    date: str
    note: str = ""


@dataclass
class RecurringTransaction:
    id: Optional[int]
    type: str
    amount_minor: int
    category_id: int
    description: str
    payment_method: str
    frequency: str
    start_date: str
    next_date: str
    end_date: Optional[str] = None
    active: bool = True
    category_name: str = ""
    category_icon: str = "tag"
    category_color: str = "#64748B"


@dataclass
class DashboardSummary:
    year: int
    month: int
    income_minor: int = 0
    expense_minor: int = 0
    savings_minor: int = 0
    savings_rate: float = 0.0
    balance_minor: int = 0
    previous_income_minor: int = 0
    previous_expense_minor: int = 0
    income_change: Optional[float] = None
    expense_change: Optional[float] = None
    budget_limit_minor: int = 0
    budget_spent_minor: int = 0
    budget_percent: float = 0.0
    budget_remaining_minor: int = 0
    daily_average_minor: int = 0
    transaction_count: int = 0
    extras: dict = field(default_factory=dict)
