

export {};

export interface Expense {
    id: number;
    amount: number;
    employee: string | null;
    status: string;
    category: string;
    approval: string;
}

function isExpense(value: unknown): value is Expense {
    if (typeof value !== "object" || value === null) {
        return false;
    }

    const expense = value as Record<string, unknown>;

    return (
        typeof expense.id === "number" &&
        Number.isFinite(expense.id) &&
        typeof expense.amount === "number" &&
        Number.isFinite(expense.amount) &&
        (typeof expense.employee === "string" || expense.employee === null) &&
        typeof expense.status === "string" &&
        typeof expense.category === "string" &&
        typeof expense.approval === "string"
    );
}

// Below function fetches expenses from a REST API endpoint
async function fetchExpenses(): Promise<Expense[]> {
    const response = await fetch("http://127.0.0.1:8000/expenses");

    if (!response.ok) {
        throw new Error(`Failed to fetch expenses: ${response.status} ${response.statusText}`);
    }

    const data: unknown = await response.json();

    if (!Array.isArray(data)) {
        throw new Error("Invalid API response: expected an array of expenses");
    }

    const invalidExpense = data.findIndex((expense) => !isExpense(expense));
    if (invalidExpense !== -1) {
        throw new Error(`Invalid API response: expense at index ${invalidExpense} does not match the Expense interface`);
    }

    return data;
}

async function main(): Promise<void> {
    const expenses = await fetchExpenses();
    console.log(expenses);
}


main().catch((error: unknown) => {
    const message = error instanceof Error ? error.message : String(error);
    console.error(message);
});