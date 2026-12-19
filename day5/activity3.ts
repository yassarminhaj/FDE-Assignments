

export {};

// Below function fetches expenses from a REST API endpoint
async function fetchExpenses(): Promise<any[]> {
    const response = await fetch("http://127.0.0.1:8000/expenses");

    if (!response.ok) {
        throw new Error(`Failed to fetch expenses: ${response.status} ${response.statusText}`);
    }

    return response.json();
}

async function main(): Promise<void> {
    const expenses = await fetchExpenses();
    console.log(expenses);
}


main().catch((error: unknown) => {
    const message = error instanceof Error ? error.message : String(error);
    console.error(message);
});