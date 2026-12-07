# function writes the dictory to the invoices.csv file
def write_csv_file(file_path, data):
    """
    Writes a list of dictionaries to a CSV file.

    :param file_path: The path to the CSV file.
    :param data: A list of dictionaries representing the rows to write to the CSV file.
    """
    import csv
    from pathlib import Path

    csv_path = Path(file_path)
    if not csv_path.is_absolute():
        csv_path = Path(__file__).resolve().parent / csv_path

    if data:
        write_header = not csv_path.exists() or csv_path.stat().st_size == 0
        if not write_header:
            with csv_path.open(mode='rb') as existing_file:
                existing_file.seek(-1, 2)
                has_trailing_newline = existing_file.read(1) == b'\n'
            if not has_trailing_newline:
                with csv_path.open(mode='ab') as existing_file:
                    existing_file.write(b'\n')

        with csv_path.open(mode='a', newline='', encoding='utf-8') as csvfile:
            fieldnames = data[0].keys()
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            if write_header:
                writer.writeheader()
            for row in data:
                writer.writerow(row)