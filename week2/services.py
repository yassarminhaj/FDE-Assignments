from decimal import Decimal

import repository

INVALID = "INVALID"
FINANCE_REVIEW = "FINANCE_REVIEW"
MANAGER_REVIEW = "MANAGER_REVIEW"
AUTO_APPROVE = "AUTO_APPROVE"

FINANCE_REVIEW_THRESHOLD = Decimal("50000")  # strictly greater than
MANAGER_REVIEW_THRESHOLD = Decimal("10000")  # greater than or equal
EQUIPMENT_REVIEW_THRESHOLD = Decimal("5000")  # greater than or equal


def has_employee_name(employee: str | None) -> bool:
    return employee is not None and employee.strip() != ""


def determine_approval(expense: dict) -> str:
    """Return the review decision for an expense dict. The first matching rule wins."""
    employee = expense.get("employee")
    category = expense.get("category") or ""
    # Decimal(str(...)) keeps float inputs like 4999.99 exact for comparisons.
    amount = Decimal(str(expense.get("amount", 0)))

    if not has_employee_name(employee):
        return INVALID
    if amount > FINANCE_REVIEW_THRESHOLD:
        return FINANCE_REVIEW
    if amount >= MANAGER_REVIEW_THRESHOLD:
        return MANAGER_REVIEW
    if category.strip().upper() == "EQUIPMENT" and amount >= EQUIPMENT_REVIEW_THRESHOLD:
        return MANAGER_REVIEW
    return AUTO_APPROVE


def with_approval(expense: dict) -> dict:
    """Return a copy of the expense dict with an "approval" key added."""
    return {**expense, "approval": determine_approval(expense)}


def summarize(expenses: list[dict]) -> dict:
    """Summarize a list of expense dicts: counts, total amount, and breakdowns."""
    by_approval = {AUTO_APPROVE: 0, MANAGER_REVIEW: 0, FINANCE_REVIEW: 0, INVALID: 0}
    by_category: dict[str, Decimal] = {}
    total_amount = Decimal("0")

    for expense in expenses:
        amount = Decimal(str(expense.get("amount", 0)))
        category = (expense.get("category") or "").strip().upper()

        by_approval[determine_approval(expense)] += 1
        by_category[category] = by_category.get(category, Decimal("0")) + amount
        total_amount += amount

    return {
        "total_claims": len(expenses),
        "total_amount": round(float(total_amount), 2),
        "by_approval": by_approval,
        "by_category": {c: round(float(a), 2) for c, a in by_category.items()},
    }

def get_summary() -> dict:
    """Load every expense from the repository and return its summary."""
    return summarize(repository.get_all_expenses())


#read expense.json and store in expense variable
def read_expenses_from_json(file_path: str) -> list[dict]:
    import json

    with open(file_path, "r") as f:
        expenses = json.load(f)
    return expenses