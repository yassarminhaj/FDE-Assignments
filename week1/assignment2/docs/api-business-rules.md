# API and Business Rules

This document is the source of truth for implementing the Inventory and Stock Management.
Requirements explicitly stated by the project owner are listed as requirements.
Items that still need a decision are called out rather than assumed.

## Purpose and boundaries
- Build an API for an electronics store to maintain products and stock levels.
- Products may be added, edited, restocked, sold, or removed.
- Stock must never become negative, and a product cannot be sold when there is insufficient stock.
- Use JSON for HTTP request and response bodies.
- Use the specified CSV file (`data/inventory.csv`) for persistent records.
- Use Python's built-in `csv` module (`DictReader` and `DictWriter`). Do not use a database, pandas, or an in-memory list as the only data store.
- Expose interactive Swagger documentation through FastAPI's `/docs` page.
- Out of scope: database.
- Out of scope: authentication.
- Out of scope: history or audit log.
- Out of scope: pagination, sorting or search.
- Out of scope: bulk import or export.
- Out of scope: UI beyond Swagger.

## Data format
The `data/inventory.csv` uses these columns:

```text
product_id,product_name,category,unit_price,quantity,reorder_level
```

The CSV header must remain present even when no rows remain.
Sample rows use a UUIDv1 `product_id` written as 22-character URL-safe Base64, for example `7e9Q4PPQEfGPsGjGrMtqfQ`.

## Planned API operations
1. `GET /products`
   Return all products. Optional query parameters:
   - `category`: exact match, case-insensitive.
   - `low_stock`: `true` or `false`. With `true`, return only low-stock products; with `false`, return only products that are not low stock.

   Example: `GET /products?low_stock=true`.
   Success: 200 OK.
2. `GET /products/{product_id}`
   Return the requested product.
   Success: 200 OK. Errors: 404 if the product does not exist.
3. `POST /products`
   Add a product and write it to `inventory.csv`. The server generates a unique `product_id` as a UUIDv1 (22-character URL-safe Base64). The client does not supply it.

   ```json
   {"product_name":"Webcam","category":"Accessories","unit_price":2200,"quantity":10,"reorder_level":3}
   ```

   Success: 201 Created. Errors: 409 for a duplicate `product_name` (case-insensitive); 422 for invalid input.
4. `PUT /products/{product_id}`
   Replace all editable fields: `product_name`, `category`, `unit_price`, `quantity`, `reorder_level`. All are mandatory. `product_id` is preserved.

   ```json
   {"product_name":"Webcam HD","category":"Accessories","unit_price":2400,"quantity":10,"reorder_level":3}
   ```

   Success: 200 OK. Errors: 404 if missing; 409 if `product_name` matches a different product's name (case-insensitive); 422 for invalid input.
5. `PATCH /products/{product_id}`
   Update only the supplied fields; fields not supplied are not changed. At least one field must be supplied; an empty body is rejected by Pydantic.

   ```json
   {"unit_price":2400,"reorder_level":4}
   ```

   Success: 200 OK. Errors: 404 if missing; 409 if a supplied `product_name` matches a different product's name (case-insensitive); 422 for invalid input or an empty body.
6. `DELETE /products/{product_id}`
   Remove the product from the CSV only when `quantity` = 0.
   Success: 204 No Content. Errors: 409 if stock remains; 404 if not found.
7. `POST /products/{product_id}/sell`
   Subtract the sold quantity from available stock and persist the new quantity. `quantity` is an integer of 1 or more.

   ```json
   {"quantity":3}
   ```

   If the requested quantity exceeds available stock, do not modify the CSV. The response holds `product_id`, `sold_quantity`, `remaining_quantity`, and `total_amount` (quantity sold x `unit_price`).
   Success: 200 OK. Errors: 404 if missing; 409 if stock is insufficient; 422 for invalid input.
8. `POST /products/{product_id}/restock`
   Add the quantity to current stock and save the result. `quantity` is an integer of 1 or more.

   ```json
   {"quantity":10}
   ```

   The response holds `product_id`, `added_quantity`, and `new_quantity`.
   Success: 200 OK. Errors: 404 if missing; 422 for invalid input.

All request and response bodies use JSON. Routes should return meaningful HTTP error responses for invalid requests and business-rule violations.

## Validation and business rules
Use Pydantic schemas for request validation. Keep HTTP-level schemas and route handling in `app/main.py`; put inventory item-specific business rules in `app/inventory_service.py`. Apply the same applicable field constraints consistently when creating or updating records.

1. `product_name`: string, 1–100 characters after stripping, not blank.
2. `category`: string, 1–50 characters after stripping, not blank.
3. `unit_price`: number greater than 0, with up to two decimal places.
4. `quantity`: integer, 0 or more, never negative.
5. `reorder_level`: integer, 0 or more.
6. All of the five fields above are required on create and `PUT`.
7. Leading and trailing spaces are stripped from `product_name` and `category` before checking and saving, so a value of only spaces counts as empty.
8. `product_name` must be unique across inventory rows, compared case-insensitively. A violation returns 409.
9. A product is low stock when `quantity <= reorder_level`.
10. A sale must request a positive integer quantity and may proceed only when sufficient stock exists. Insufficient stock returns 409 and leaves the CSV unchanged.
11. A restock must add a positive integer quantity; it must not replace the existing quantity.
12. `DELETE` is allowed only when the product's `quantity` equals 0. Otherwise return 409 Conflict.
13. `PUT` and `PATCH` may set `quantity` directly (to correct a stock count). Rules 4 and 6 still apply, so it can never be negative.
14. `product_id` is a UUIDv1 written as 22-character URL-safe Base64, generated by the server and never supplied by the client.
15. Errors use FastAPI's default `{"detail": ...}` shape.

## Persistence requirements
- After each successful write operation, persist the updated records to CSV before reporting success.
- Preserve the CSV headers when writing records, including after the last row is deleted.
- A failed sale (insufficient stock) must not modify the CSV.

## Error responses
- 404: the product does not exist.
- 409: a conflict: duplicate `product_name`, insufficient stock for a sale, or deleting a product that still has stock.
- 422: invalid input, including an empty `PATCH` body.
- 500: a storage failure, such as the CSV being unreadable or unwritable.
- Error bodies use FastAPI's default `{"detail": ...}` shape.
