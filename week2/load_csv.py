# function to Convert your csv to json (skip the last row alone)
def csv_to_json(csv_file_path, json_file_path):
    import csv
    import json

    try:
        # Read the CSV file and skip the last row
        with open(csv_file_path, mode='r', newline='', encoding='utf-8') as csv_file:
            csv_reader = csv.DictReader(csv_file)
            rows = list(csv_reader)

        # Business rule: id -> int, amount -> float; skip rows that can't be converted
        data = []
        seen_ids = set()
        skipped_ids = []
        for row in rows:
            try:
                row['id'] = int(row['id'])
                row['amount'] = float(row['amount'])
            except ValueError:
                #prints the error and skips adding the row to json file
                print(f"Value Error: could not convert row {row} to the required types. Skips this row.")
                skipped_ids.append(row['id'])
                continue

            # Skip zero or negative amounts
            if row['amount'] <= 0:
                skipped_ids.append(row['id'])
                print(f"Business Error: amount is zero or negative for row {row}. Skips this row.")
                continue

            # Skip duplicate ids (keep the first)
            if row['id'] in seen_ids:
                skipped_ids.append(row['id'])
                print(f"Business Error: duplicate id for row {row}. Skips this row.")
                continue
            seen_ids.add(row['id'])

            # Empty employee -> None (not skipped)
            if not row['employee']:
                row['employee'] = None

            row['status'] = 'PENDING'
            data.append(row)

        # Write the data to a JSON file
        with open(json_file_path, mode='w', encoding='utf-8') as json_file:
            json.dump(data, json_file, indent=2)

        print(f"Loaded {len(data)}, skipped {len(skipped_ids)} (ids {', '.join(map(str, skipped_ids))})")
    except FileNotFoundError:
        print(f"Error: file not found: {csv_file_path}")
    except PermissionError as e:
        print(f"Error: permission denied: {e.filename}")
    except csv.Error as e:
        print(f"Error: invalid CSV in {csv_file_path}: {e}")
    except UnicodeDecodeError as e:
        print(f"Error: could not decode {csv_file_path} as UTF-8: {e}")
    except OSError as e:
        print(f"Error: I/O failure: {e}")

csv_file_path = 'data/expenses.csv'
json_file_path = 'data/expenses.json'
csv_to_json(csv_file_path, json_file_path)