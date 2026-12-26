interface Invoice {
    invoice_id: number
    amount: number
    date: string
    status: string
    product: string
}

function isNonEmptyString(value: unknown): value is string {
    return typeof value === "string" && value.trim() !== ""
}

// True only for a real calendar date written as YYYY-MM-DD
function isRealDate(value: unknown): value is string {
    if (typeof value !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(value)) {
        return false
    }
    // An impossible date such as 2026-02-30 is either rejected or rolled over to another day
    const parsed = new Date(`${value}T00:00:00Z`)
    return !Number.isNaN(parsed.getTime()) && parsed.toISOString().startsWith(value)
}

// Returns every reason a record is not a valid invoice; an empty list means it is valid
function getInvoiceErrors(record: unknown): string[] {
    if (typeof record !== "object" || record === null) {
        return ["record is not an object"]
    }
    const fields = record as Record<string, unknown>
    const errors: string[] = []

    function check(name: keyof Invoice, passes: (value: unknown) => boolean, expected: string): void {
        const value = fields[name]
        if (value === undefined) {
            errors.push(`${name} is missing`)
        } else if (!passes(value)) {
            errors.push(`${name} must be ${expected}, got ${typeof value} ${JSON.stringify(value)}`)
        }
    }

    check("invoice_id", Number.isInteger, "a whole number")
    check("amount", (v) => typeof v === "number" && Number.isFinite(v) && v >= 0, "a number, zero or more")
    check("date", isRealDate, "a real date as YYYY-MM-DD")
    check("status", isNonEmptyString, "a non-blank string")
    check("product", isNonEmptyString, "a non-blank string")
    return errors
}

function isValidInvoice(record: unknown): record is Invoice {
    return getInvoiceErrors(record).length === 0
}

// Sample invoice records: 3 valid, 3 broken.
// Typed as unknown[] because the broken records do not match the Invoice shape.
const sampleInvoices: unknown[] = [
    // Valid
    { invoice_id: 10001, amount: 1250.0, date: "2026-11-03", status: "paid", product: "Laptop Stand" },
    { invoice_id: 10002, amount: 480.5, date: "2026-11-10", status: "pending", product: "Wireless Mouse" },
    { invoice_id: 10003, amount: 3200.0, date: "2026-11-18", status: "overdue", product: "Monitor" },

    // Broken: missing field (no amount)
    { invoice_id: 10004, date: "2026-11-22", status: "paid", product: "Keyboard" },

    // Broken: wrong type (amount is a string, not a number)
    { invoice_id: 10005, amount: "750.00", date: "2026-12-01", status: "pending", product: "Webcam" },

    // Broken: right type, impossible value (30 February does not exist)
    { invoice_id: 10006, amount: 99.99, date: "2026-02-30", status: "paid", product: "USB Hub" },
]

// Separate the valid and invalid records
const validInvoices: Invoice[] = []
const invalidRecords: unknown[] = []

for (const record of sampleInvoices) {
    if (isValidInvoice(record)) {
        validInvoices.push(record)
    } else {
        invalidRecords.push(record)
    }
}

console.log("INVOICE VALIDATION REPORT")
console.log(`Records checked: ${sampleInvoices.length}`)
console.log(`Valid: ${validInvoices.length}`)
console.log(`Invalid: ${invalidRecords.length}`)

console.log("\nValid records")
for (const invoice of validInvoices) {
    console.log(`  ${invoice.invoice_id}  ${invoice.product}  ${invoice.amount.toFixed(2)}`)
}

console.log("\nInvalid records")
for (const record of invalidRecords) {
    const id = (record as Partial<Invoice> | null)?.invoice_id ?? "(no id)"
    console.log(`  ${id}  ${getInvoiceErrors(record).join("; ")}`)
}
