# Function that takes invoice-id and deletes the corresponding list item dictionary from the csv file
def delete_invoice(invoice_id):
    """
    Deletes a row from the invoices.csv file based on the provided invoice ID.

    :param invoice_id: The ID of the invoice to delete.
    """
    import csv
    from pathlib import Path

    csv_path = Path('data/invoices.csv')
    if not csv_path.is_absolute():
        csv_path = Path(__file__).resolve().parent / csv_path

    if not csv_path.exists():
        print(f"File {csv_path} does not exist.")
        return

    # Read all rows from the CSV file
    with csv_path.open(mode='r', newline='', encoding='utf-8') as csvfile:
        reader = csv.DictReader(csvfile)
        rows = list(reader)

    # Filter out the row with the matching invoice ID
    updated_rows = [row for row in rows if row.get('invoice_id') != str(invoice_id)]

    # Write the updated rows back to the CSV file
    with csv_path.open(mode='w', newline='', encoding='utf-8') as csvfile:
        fieldnames = reader.fieldnames
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(updated_rows)

    print(f"Invoice with ID {invoice_id} has been deleted.")