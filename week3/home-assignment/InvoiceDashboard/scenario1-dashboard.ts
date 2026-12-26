const BACK_END = "http://127.0.0.1:8000"

// Shape of each item returned by GET /invoices
interface Invoice {
    invoice_id: number
    amount: number
    date: string
    status: string
    product: string
}

let invoices: Invoice[] = []

async function fetchInvoices(): Promise<void> {
    const response = await fetch(`${BACK_END}/invoices`)
    if (!response.ok) {
        throw new Error(`GET /invoices failed: ${response.status} ${response.statusText}`)
    }
    invoices = await response.json() as Invoice[]
}

function getTotalInvoiceCount(): number {
    return invoices.length
}

function getTotalInvoiceAmount(): number {
    return invoices.reduce((total, invoice) => total + invoice.amount, 0)
}

function getHighestValueInvoice(): Invoice | undefined {
    let highest: Invoice | undefined
    for (const invoice of invoices) {
        if (highest === undefined || invoice.amount > highest.amount) {
            highest = invoice
        }
    }
    return highest
}

function getUniqueProducts(): string[] {
    return [...new Set(invoices.map((invoice) => invoice.product))]
}

function getTotalAmountByProduct(): Record<string, number> {
    const totals: Record<string, number> = {}
    for (const invoice of invoices) {
        totals[invoice.product] = (totals[invoice.product] ?? 0) + invoice.amount
    }
    return totals
}

function filterByInvoiceNumber(invoiceNumber: number): Invoice | undefined {
    const match = invoices.find((invoice) => invoice.invoice_id === invoiceNumber)
    if (match === undefined) {
        console.log("No such invoice")
    } else {
        console.log(match)
    }
    return match
}

fetchInvoices()
    .then(() => {
        console.log(`Total invoices: ${getTotalInvoiceCount()}`)
        console.log(`Total amount: ${getTotalInvoiceAmount()}`)
        console.log("Highest value invoice:", getHighestValueInvoice())
        console.log("Products:", getUniqueProducts())
        console.log("Total amount by product:", getTotalAmountByProduct())

        const invoiceNumber = 10002
        filterByInvoiceNumber(invoiceNumber)
    })
    .catch((error) => console.error(error))

