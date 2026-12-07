from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import FileResponse, HTMLResponse
from read_csv import read_csv_file

app = FastAPI(docs_url=None)


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def root():
    """Serve a simple page that points browsers to the API and favicon."""
    return """
    <!DOCTYPE html>
    <html>
      <head>
        <title>Invoice Handling API</title>
        <link rel="icon" href="/favicon.ico?v=3" type="image/x-icon">
      </head>
      <body>
        <h1>Invoice API</h1>
        <p><a href="/invoices">View invoices</a></p>
        <p><a href="/docs">Open API documentation</a></p>
      </body>
    </html>
    """


@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    favicon_path = Path(__file__).resolve().parent / "favicon.ico"
    if not favicon_path.is_file():
        raise HTTPException(status_code=404, detail="favicon.ico not found")
    return FileResponse(favicon_path, media_type="image/x-icon")


@app.get("/docs", include_in_schema=False)
def swagger_docs():
    return get_swagger_ui_html(
        openapi_url=app.openapi_url,
        title=f"{app.title} - Swagger UI",
        swagger_favicon_url="/favicon.ico?v=3",
        oauth2_redirect_url=app.swagger_ui_oauth2_redirect_url,
        swagger_ui_parameters=app.swagger_ui_parameters,
    )


@app.get("/invoices")
def get_invoices():
    """
    Endpoint to retrieve filtered invoices.

    :return: A list of filtered invoices.
    """
    return read_csv_file('data/invoices.csv')

@app.get("/invoices/{invoice_id}")
def get_invoice_by_id(invoice_id: str):
    """
    Endpoint to retrieve a specific invoice by its ID.

    :param invoice_id: The ID of the invoice to retrieve.
    :return: The invoice with the specified ID, or an error message if not found.
    """
    invoices = read_csv_file('data/invoices.csv')
    for invoice in invoices:
        if invoice['invoice_id'] == invoice_id:
            return invoice['amount']
    return {"error": "Invoice not found"}

@app.post("/write-invoice")
def write_invoice(data: dict):
    """
    Endpoint to write a new invoice to the CSV file.

    :return: A success message after writing the invoice.
    """
    from write_csv import write_csv_file

    new_invoice = data
    write_csv_file('data/invoices.csv', [new_invoice])
    return {"message": "Invoice written successfully"}

@app.delete("/delete-invoice/{invoice_id}")
def delete_invoice(invoice_id: str):
    """
    Endpoint to delete an invoice by its ID.

    :param invoice_id: The ID of the invoice to delete.
    :return: A success message after deleting the invoice.
    """
    from delete_csv import delete_invoice

    delete_invoice(invoice_id)
    return {"message": f"Invoice with ID {invoice_id} has been deleted."}