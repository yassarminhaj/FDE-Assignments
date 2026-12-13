# function to Convert your csv to json (skip the last row alone)
def csv_to_json(csv_file_path, json_file_path):
    import csv
    import json

    # Read the CSV file and skip the last row
    with open(csv_file_path, mode='r', newline='', encoding='utf-8') as csv_file:
        csv_reader = csv.DictReader(csv_file)
        data = list(csv_reader)[:-1]  # Skip the last row

    # Write the data to a JSON file
    with open(json_file_path, mode='w', encoding='utf-8') as json_file:
        json.dump(data, json_file, indent=4)

# Below function read json in reverse order and print it
def read_json_reverse(json_file_path):
    import json

    # Read the JSON file
    with open(json_file_path, mode='r', encoding='utf-8') as json_file:
        data = json.load(json_file)

    # Print the data in reverse order
    for item in reversed(data):
        print(item) 

# This function returns the specific element passed as part of its parameter
def get_element_from_json(json_file_path, index):
    import json

    # Read the JSON file
    with open(json_file_path, mode='r', encoding='utf-8') as json_file:
        data = json.load(json_file)

    # Return the specific element based on the index
    if 0 <= index < len(data):
        return data[index]
    else:
        return None  # Return None if the index is out of bounds
    
csv_file_path = 'data/invoices.csv'  # Replace with your CSV file path  
json_file_path = 'data/invoices.json'  # Replace with your desired JSON file path
#csv_to_json(csv_file_path, json_file_path)
#read_json_reverse(json_file_path)



get_element = get_element_from_json(json_file_path, 2)['vendor_name']  # Replace 2 with the desired index
print(get_element)

json_pydantic = 'data/amazon_inventory.json'  
get_element = get_element_from_json(json_pydantic, 2)['product_id']  # Replace 2 with the desired index
print(get_element)
