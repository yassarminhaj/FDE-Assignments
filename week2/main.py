from fastapi import FastAPI, HTTPException

import repository
import services
from models import Expense, ExpenseWithApproval

app = FastAPI()


@app.get("/expenses", response_model=list[ExpenseWithApproval])
def list_expenses():
    """Return every expense with its approval decision added."""
    expenses = repository.get_all_expenses()
    return [services.with_approval(e) for e in expenses]


@app.get("/expenses/{expense_id}", response_model=ExpenseWithApproval)
def get_expense(expense_id: int):
    """Return one expense with its approval decision, or 404 if it does not exist."""
    expense = repository.get_expense(expense_id)
    if expense is None:
        raise HTTPException(status_code=404, detail="Expense not found")
    return services.with_approval(expense)


@app.post("/expenses", response_model=ExpenseWithApproval, status_code=201)
def create_expense(expense: Expense):
    """Save a new expense and return it with its approval, or 400 if the id already exists."""
    created = repository.add_expense(expense.model_dump())
    if created is None:
        raise HTTPException(status_code=400, detail="Expense id already exists")
    return services.with_approval(created)


@app.delete("/expenses/{expense_id}")
def delete_expense(expense_id: int):
    """Delete an expense by id, or return 404 if it does not exist."""
    if not repository.delete_expense(expense_id):
        raise HTTPException(status_code=404, detail="Expense not found")
    return {"deleted": expense_id}


@app.get("/summary")
def get_summary():
    """Return counts, total amount, and breakdowns across all expenses."""
    return services.get_summary()
