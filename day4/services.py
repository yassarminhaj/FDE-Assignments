"""Business operations for invoices."""

if __package__:
    from . import repository
    from .models import Invoice
else:
    import repository
    from models import Invoice


class DuplicateInvoiceError(ValueError):
    """Raised when an invoice ID is already in use."""


def list_invoices() -> list[Invoice]:
    """Return all invoices, validating stored data."""
    try:
        data = repository.read_invoices_from_file(repository.file_path)
        return [Invoice.model_validate(item) for item in data]
    except (TypeError, ValueError) as error:
        raise ValueError("Stored invoice data is invalid.") from error


def get_invoice_by_id(invoice_id: str) -> Invoice:
    """Return one invoice or raise a clear error when it is missing."""
    if not invoice_id or not invoice_id.strip():
        raise ValueError("Invoice ID cannot be empty.")

    data = repository.get_invoice_by_id(invoice_id)
    if data is None:
        raise LookupError(f"Invoice '{invoice_id}' was not found.")
    return Invoice.model_validate(data)


def create_invoice(invoice_data: Invoice | dict[str, object]) -> Invoice:
    """Validate and create an invoice without allowing duplicate IDs."""
    invoice = Invoice.model_validate(invoice_data)

    for existing in list_invoices():
        if existing.invoice_id == invoice.invoice_id:
            raise DuplicateInvoiceError(
                f"Invoice '{invoice.invoice_id}' already exists."
            )

    invoices = repository.read_invoices_from_file(repository.file_path)
    invoices.append(invoice.model_dump(mode="json"))
    try:
        repository.write_invoices_to_file(repository.file_path, invoices)
    except OSError as error:
        raise RuntimeError("Unable to save the invoice.") from error
    return invoice


def update_invoice(
    invoice_id: str,
    updated_data: Invoice | dict[str, object],
) -> Invoice:
    """Update an existing invoice while preserving the rest of its data."""
    if not invoice_id or not invoice_id.strip():
        raise ValueError("Invoice ID cannot be empty.")

    existing_data = repository.get_invoice_by_id(invoice_id)
    if existing_data is None:
        raise LookupError(f"Invoice '{invoice_id}' was not found.")

    if isinstance(updated_data, Invoice):
        update = updated_data.model_dump(mode="json")
    else:
        update = dict(updated_data)

    if "invoice_id" in update and update["invoice_id"] != invoice_id:
        raise ValueError("Invoice ID cannot be changed.")

    merged_data = {**existing_data, **update}
    invoice = Invoice.model_validate(merged_data)

    try:
        updated = repository.update_invoice(invoice_id, invoice.model_dump(mode="json"))
    except OSError as error:
        raise RuntimeError("Unable to update the invoice.") from error
    if updated is None:
        raise LookupError(f"Invoice '{invoice_id}' was not found.")
    return Invoice.model_validate(updated)


def delete_invoice(invoice_id: str) -> bool:
    """Delete an existing invoice or raise a clear error when missing."""
    if not invoice_id or not invoice_id.strip():
        raise ValueError("Invoice ID cannot be empty.")
    if repository.get_invoice_by_id(invoice_id) is None:
        raise LookupError(f"Invoice '{invoice_id}' was not found.")

    try:
        deleted = repository.delete_invoice(invoice_id)
    except OSError as error:
        raise RuntimeError("Unable to delete the invoice.") from error
    if not deleted:
        raise LookupError(f"Invoice '{invoice_id}' was not found.")
    return True