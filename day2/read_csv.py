def read_csv_file(file_path):
    """
    Reads a CSV file and returns its contents as a list of dictionaries.

    :param file_path: The path to the CSV file.
    :return: A list of dictionaries representing the rows in the CSV file.
    """
    import csv
    from pathlib import Path

    data = []
    csv_path = Path(file_path)
    if not csv_path.is_absolute():
        csv_path = Path(__file__).resolve().parent / csv_path

    with csv_path.open(mode='r', newline='', encoding='utf-8') as csvfile:
        reader = csv.DictReader(csvfile)
        for row in reader:
            data.append(row)
    
    return data

csv_file_path = 'data/invoices.csv'


"""
    Filters the invoices based on the specified criteria:
    - Amount greater than 50000
    - Vendor name contains the character 's'
    - handle the try except to avoid any blank or invalid values

    :param data: A list of dictionaries representing the rows in the CSV file.
    :return: A list of filtered dictionaries.
    """

def filter_invoices(data):
    
    filtered_data = []
    for row in data:
        try:
            amount = float(row.get('amount', 0))
            vendor = row.get('vendor_name', '').lower()
            if amount > 50000 and 's' in vendor:
                filtered_data.append(row)
        except (ValueError, TypeError):
            # Handle the case where amount is not a valid float
            print(f"Skipping row due to invalid amount: {row}")
            continue
    
    return filtered_data

if __name__ == "__main__":
    csv_data = read_csv_file(csv_file_path)
    print(csv_data)
    print(filter_invoices(csv_data))
