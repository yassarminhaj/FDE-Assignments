import json
from pathlib import Path

file_path = str(Path(__file__).resolve().parent / "data" / "invoices.json")


def read_invoices_from_file(file_path: str) -> list[dict]:
    try:
        with open(file_path, "r", encoding="utf-8") as file:
            data = json.load(file)
    except FileNotFoundError:
        return []
    except json.JSONDecodeError:
        raise ValueError("Invalid JSON format in the file.")

    if not isinstance(data, list):
        raise ValueError("Invoice JSON must contain a list.")
    if not all(isinstance(invoice, dict) for invoice in data):
        raise ValueError("Each invoice must be a JSON object.")
    return data


def write_invoices_to_file(file_path: str, invoices: list[dict]) -> None:
    with open(file_path, "w", encoding="utf-8") as file:
        json.dump(invoices, file, indent=2)
        file.write("\n")

# Read a specific invoice by its ID from the invoices.json file.
def get_invoice_by_id(invoice_id: str) -> dict | None:
    invoices = read_invoices_from_file(file_path)
    for invoice in invoices:
        if invoice.get("invoice_id") == invoice_id:
            return invoice
    return None

# Update an existing invoice in the invoices.json file.
def update_invoice(invoice_id: str, updated_data: dict) -> dict | None:
    invoices = read_invoices_from_file(file_path)
    for index, invoice in enumerate(invoices):
        if invoice.get("invoice_id") == invoice_id:
            invoices[index].update(updated_data)
            write_invoices_to_file(file_path, invoices)
            return invoices[index]
    return None

# delete an invoice by its ID from the invoices.json file.
def delete_invoice(invoice_id: str) -> bool:
    invoices = read_invoices_from_file(file_path)
    for index, invoice in enumerate(invoices):
        if invoice.get("invoice_id") == invoice_id:
            del invoices[index]
            write_invoices_to_file(file_path, invoices)
            return True
    return False