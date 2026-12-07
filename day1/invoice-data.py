
invoice_data = [
    {"id": "ABC Ltd", "vendor": "ABC Ltd", "amount": 85000.00},
    {"id": "XYZ Corp", "vendor": "XYZ Corp", "amount": 142500.00},
    {"id": "ABC Ltd", "vendor": "ABC Ltd", "amount": 550000.00},
    {"id": "Delta Ltd", "vendor": "Delta Ltd", "amount": 25000.00},
    {"id": "XYZ Corp", "vendor": "XYZ Corp", "amount": 47500.00},
    {"id": "ABC Ltd", "vendor": "ABC Ltd", "amount": 120000.00}]

total_by_vendor = {}

for invoice in invoice_data:

    vendor_name = invoice['vendor']
    if vendor_name in total_by_vendor:
        total_by_vendor[vendor_name] += invoice['amount']
    else:
        total_by_vendor[vendor_name] = invoice['amount']

for vendor_name, total_amount in total_by_vendor.items():
    print(f"{vendor_name}: ${total_amount:,.2f}")

escalated = []

for invoice in invoice_data:
    amount = invoice["amount"]
    if amount > 500000:
        approver = "Finance Controller"
    elif amount > 100000:
        approver = "Manager"
    else:
        approver = "Standard Process"

    invoice["approver"] = approver
    print(f"{invoice['id']} -> {approver}")

    if approver != "Standard Process":
        escalated.append(invoice["id"])

print(escalated)
print(len(escalated))
