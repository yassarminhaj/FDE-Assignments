import csv
from decimal import Decimal

import pytest

from app import inventory_service as svc
from tests.conftest import REAL_CSV

HEADER = "product_id,product_name,category,unit_price,quantity,reorder_level\n"


# --- Step 3: fixture --------------------------------------------------------


def test_fixture_is_a_wired_temp_copy(data_file):
    assert svc.CSV_PATH == data_file
    assert svc.CSV_PATH != REAL_CSV


def test_real_csv_is_unreachable_by_default():
    assert svc.CSV_PATH != REAL_CSV
    with pytest.raises(svc.StorageError):
        svc.read_all()


# --- Step 4: storage --------------------------------------------------------


def test_read_fixture(data_file):
    rows = svc.read_all()
    assert [r["product_name"] for r in rows] == ["Keyboard", "Mouse", "Monitor"]
    assert rows[0]["unit_price"] == Decimal("800")
    assert rows[0]["quantity"] == 15
    assert rows[0]["reorder_level"] == 5


def test_write_then_reread(data_file):
    rows = svc.read_all()
    rows.append(
        {"product_id": "x", "product_name": "Cable", "category": "Accessories",
         "unit_price": Decimal("99.50"), "quantity": 3, "reorder_level": 1}
    )
    svc.write_all(rows)
    again = svc.read_all()
    assert len(again) == 4
    assert again[-1]["unit_price"] == Decimal("99.50")
    assert again[-1]["quantity"] == 3


def test_header_kept_after_last_row_removed(data_file):
    svc.write_all([])
    assert data_file.read_text(encoding="utf-8") == HEADER
    assert svc.read_all() == []


def test_edit_rows_saves_on_success(data_file):
    with svc.edit_rows() as rows:
        rows.pop()
    assert len(svc.read_all()) == 2


def test_edit_rows_does_not_save_on_error(data_file):
    before = data_file.read_bytes()
    with pytest.raises(RuntimeError):
        with svc.edit_rows() as rows:
            rows.clear()
            raise RuntimeError("boom")
    assert data_file.read_bytes() == before


def test_id_is_22_chars_url_safe_uuid1():
    import base64, uuid
    new_id = svc.generate_id([])
    assert len(new_id) == 22
    assert set(new_id) <= set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_")
    assert uuid.UUID(bytes=base64.urlsafe_b64decode(new_id + "==")).version == 1


def test_ids_are_unique():
    ids = {svc.generate_id([]) for _ in range(500)}
    assert len(ids) == 500


def test_generate_id_regenerates_on_collision(monkeypatch):
    candidates = iter(["dup", "dup", "fresh"])
    monkeypatch.setattr(svc, "_new_uuid1_id", lambda: next(candidates))
    assert svc.generate_id(["dup"]) == "fresh"


def test_wrong_header_is_storage_error(data_file):
    data_file.write_text("a,b,c\n1,2,3\n")
    with pytest.raises(svc.StorageError):
        svc.read_all()


def test_bad_number_is_storage_error(data_file):
    data_file.write_text(HEADER + "id1,Cable,Accessories,abc,3,1\n")
    with pytest.raises(svc.StorageError):
        svc.read_all()


def test_write_os_failure_raises_storage_error_and_keeps_file(data_file, monkeypatch):
    before = data_file.read_bytes()

    def fail_replace(*a, **k):
        raise OSError("disk full")

    monkeypatch.setattr(svc.os, "replace", fail_replace)
    with pytest.raises(svc.StorageError):
        svc.write_all([])
    assert data_file.read_bytes() == before
    assert list(data_file.parent.glob("*.tmp")) == []


# --- Step 5: reads ----------------------------------------------------------

KEYBOARD_ID = "7e9Q4PPQEfGPsGjGrMtqfQ"


def test_list_all(client):
    r = client.get("/products")
    assert r.status_code == 200
    assert [p["product_name"] for p in r.json()] == ["Keyboard", "Mouse", "Monitor"]
    assert r.json()[0] == {
        "product_id": KEYBOARD_ID, "product_name": "Keyboard", "category": "Accessories",
        "unit_price": 800.0, "quantity": 15, "reorder_level": 5,
    }


def test_category_filter_is_case_insensitive(client):
    for value in ("Accessories", "accessories", "ACCESSORIES"):
        names = [p["product_name"] for p in client.get("/products", params={"category": value}).json()]
        assert names == ["Keyboard", "Mouse"]


def test_category_filter_is_exact(client):
    assert client.get("/products", params={"category": "Access"}).json() == []


def test_category_filter_no_match_is_empty_200(client):
    r = client.get("/products", params={"category": "Cables"})
    assert r.status_code == 200 and r.json() == []


def test_low_stock_true(client):
    names = [p["product_name"] for p in client.get("/products", params={"low_stock": "true"}).json()]
    assert names == ["Mouse"]  # 4 <= 5


def test_low_stock_false(client):
    names = [p["product_name"] for p in client.get("/products", params={"low_stock": "false"}).json()]
    assert names == ["Keyboard", "Monitor"]


def test_low_stock_boundary_equal_counts_as_low(data_file):
    svc.write_all([{"product_id": "a", "product_name": "A", "category": "C",
                    "unit_price": Decimal("1"), "quantity": 5, "reorder_level": 5}])
    assert len(svc.list_products(low_stock=True)) == 1
    assert svc.list_products(low_stock=False) == []


def test_category_and_low_stock_combine(client):
    r = client.get("/products", params={"category": "accessories", "low_stock": "false"})
    assert [p["product_name"] for p in r.json()] == ["Keyboard"]


def test_invalid_low_stock_is_422(client):
    assert client.get("/products", params={"low_stock": "maybe"}).status_code == 422


def test_get_one(client):
    r = client.get(f"/products/{KEYBOARD_ID}")
    assert r.status_code == 200
    assert r.json()["product_name"] == "Keyboard"


def test_get_missing_is_404(client):
    r = client.get("/products/doesnotexist")
    assert r.status_code == 404
    assert r.json() == {"detail": "Product not found"}


def test_list_empty_inventory(client, data_file):
    svc.write_all([])
    r = client.get("/products")
    assert r.status_code == 200 and r.json() == []


def test_storage_failure_is_500(client, data_file):
    data_file.write_text("garbage\n")
    r = client.get("/products")
    assert r.status_code == 500
    assert "detail" in r.json()


# --- Step 6: writes ---------------------------------------------------------

WEBCAM = {"product_name": "Webcam", "category": "Accessories",
          "unit_price": Decimal("2200"), "quantity": 10, "reorder_level": 3}


def _raw_rows(path):
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_create_is_saved_to_csv(data_file):
    product = svc.create_product(WEBCAM)
    assert len(product["product_id"]) == 22
    raw = _raw_rows(data_file)
    assert len(raw) == 4
    assert raw[-1] == {**{k: str(v) for k, v in WEBCAM.items()}, "product_id": product["product_id"]}
    assert svc.get_product(product["product_id"])["product_name"] == "Webcam"


def test_create_gives_distinct_ids(data_file):
    a = svc.create_product(WEBCAM)
    b = svc.create_product({**WEBCAM, "product_name": "Webcam 2"})
    assert a["product_id"] != b["product_id"]


def test_create_ignores_client_supplied_id(data_file):
    product = svc.create_product({**WEBCAM, "product_id": "mine"})
    assert product["product_id"] != "mine"


def test_replace_saves_and_keeps_id(data_file):
    new = {"product_name": "Keyboard Pro", "category": "Input", "unit_price": Decimal("1200.50"),
           "quantity": 2, "reorder_level": 1}
    result = svc.replace_product(KEYBOARD_ID, new)
    assert result["product_id"] == KEYBOARD_ID
    raw = _raw_rows(data_file)
    assert len(raw) == 3
    assert raw[0] == {"product_id": KEYBOARD_ID, "product_name": "Keyboard Pro", "category": "Input",
                      "unit_price": "1200.50", "quantity": "2", "reorder_level": "1"}


def test_update_leaves_unsupplied_fields_unchanged(data_file):
    result = svc.update_product(KEYBOARD_ID, {"unit_price": Decimal("900"), "reorder_level": 7})
    assert result["unit_price"] == Decimal("900")
    assert result["reorder_level"] == 7
    assert result["product_name"] == "Keyboard"
    assert result["category"] == "Accessories"
    assert result["quantity"] == 15
    raw = _raw_rows(data_file)[0]
    assert (raw["product_name"], raw["quantity"], raw["unit_price"], raw["reorder_level"]) == (
        "Keyboard", "15", "900", "7")


def test_update_cannot_change_id(data_file):
    result = svc.update_product(KEYBOARD_ID, {"product_id": "hacked", "quantity": 1})
    assert result["product_id"] == KEYBOARD_ID
    assert _raw_rows(data_file)[0]["product_id"] == KEYBOARD_ID


def test_delete_removes_row_and_keeps_others(data_file):
    svc.update_product(KEYBOARD_ID, {"quantity": 0})
    svc.delete_product(KEYBOARD_ID)
    assert [r["product_name"] for r in _raw_rows(data_file)] == ["Mouse", "Monitor"]
    with pytest.raises(svc.ProductNotFound):
        svc.get_product(KEYBOARD_ID)


def test_delete_last_row_keeps_header(data_file):
    for p in svc.read_all():
        svc.update_product(p["product_id"], {"quantity": 0})
        svc.delete_product(p["product_id"])
    assert data_file.read_text(encoding="utf-8") == HEADER


@pytest.mark.parametrize("call", [
    lambda: svc.replace_product("nope", WEBCAM),
    lambda: svc.update_product("nope", {"quantity": 1}),
    lambda: svc.delete_product("nope"),
])
def test_write_on_missing_product_is_not_found_and_changes_nothing(data_file, call):
    before = data_file.read_bytes()
    with pytest.raises(svc.ProductNotFound):
        call()
    assert data_file.read_bytes() == before


def test_failed_save_reports_error_and_keeps_csv(data_file, monkeypatch):
    before = data_file.read_bytes()
    monkeypatch.setattr(svc.os, "replace", lambda *a, **k: (_ for _ in ()).throw(OSError("full")))
    with pytest.raises(svc.StorageError):
        svc.create_product(WEBCAM)
    assert data_file.read_bytes() == before


# --- Step 7: schemas --------------------------------------------------------
# Checked on the models directly; the HTTP 422 mapping is confirmed through the
# routes in step 8.

from pydantic import ValidationError

from app.main import (
    ProductCreate, ProductPatch, ProductReplace, RestockRequest, SellRequest,
    RestockResponse, SellResponse,
)

VALID = {"product_name": "Webcam", "category": "Accessories", "unit_price": 2200,
         "quantity": 10, "reorder_level": 3}


def _bad_fields(model, body):
    with pytest.raises(ValidationError) as exc:
        model.model_validate(body)
    return {e["loc"][0] for e in exc.value.errors() if e["loc"]}


@pytest.mark.parametrize("model", [ProductCreate, ProductReplace])
def test_valid_body_is_accepted(model):
    m = model.model_validate(VALID)
    assert m.unit_price == Decimal("2200") and m.quantity == 10


@pytest.mark.parametrize("model", [ProductCreate, ProductReplace])
@pytest.mark.parametrize("field", list(VALID))
def test_missing_field_is_rejected(model, field):
    body = {k: v for k, v in VALID.items() if k != field}
    assert _bad_fields(model, body) == {field}


@pytest.mark.parametrize("field", ["product_name", "category"])
@pytest.mark.parametrize("value", ["", "   ", "\t"])
def test_blank_or_space_only_text_is_rejected(field, value):
    assert _bad_fields(ProductCreate, {**VALID, field: value}) == {field}


def test_text_is_stripped():
    m = ProductCreate.model_validate({**VALID, "product_name": "  Webcam  ", "category": " Cams "})
    assert (m.product_name, m.category) == ("Webcam", "Cams")


def test_length_limits():
    assert ProductCreate.model_validate({**VALID, "product_name": "a" * 100, "category": "b" * 50})
    assert _bad_fields(ProductCreate, {**VALID, "product_name": "a" * 101}) == {"product_name"}
    assert _bad_fields(ProductCreate, {**VALID, "category": "b" * 51}) == {"category"}
    # the limit applies after stripping
    assert ProductCreate.model_validate({**VALID, "product_name": " " + "a" * 100 + " "})


@pytest.mark.parametrize("field,value", [
    ("product_name", 5), ("category", None), ("unit_price", "10"), ("unit_price", True),
    ("unit_price", None), ("quantity", "5"), ("quantity", 5.5), ("quantity", True),
    ("reorder_level", "1"), ("reorder_level", 1.0), ("reorder_level", None),
])
def test_wrong_type_is_rejected(field, value):
    assert _bad_fields(ProductCreate, {**VALID, field: value}) == {field}


@pytest.mark.parametrize("value", [0, -1, -0.5, 10.123, 1.005, 0.001])
def test_bad_price_is_rejected(value):
    assert _bad_fields(ProductCreate, {**VALID, "unit_price": value}) == {"unit_price"}


@pytest.mark.parametrize("value,expected", [(0.01, "0.01"), (99.5, "99.5"), (99.99, "99.99"), (800, "800")])
def test_good_price_is_accepted(value, expected):
    assert ProductCreate.model_validate({**VALID, "unit_price": value}).unit_price == Decimal(expected)


@pytest.mark.parametrize("field", ["quantity", "reorder_level"])
def test_negative_count_is_rejected(field):
    assert _bad_fields(ProductCreate, {**VALID, field: -1}) == {field}


@pytest.mark.parametrize("field", ["quantity", "reorder_level"])
def test_zero_count_is_accepted(field):
    assert ProductCreate.model_validate({**VALID, field: 0})


def test_client_supplied_id_or_unknown_field_is_rejected():
    assert _bad_fields(ProductCreate, {**VALID, "product_id": "x"}) == {"product_id"}
    assert _bad_fields(ProductReplace, {**VALID, "colour": "red"}) == {"colour"}
    assert _bad_fields(ProductPatch, {"product_id": "x"}) == {"product_id"}


def test_patch_accepts_partial_bodies():
    m = ProductPatch.model_validate({"unit_price": 2400, "reorder_level": 4})
    assert m.model_dump(exclude_unset=True) == {"unit_price": Decimal("2400"), "reorder_level": 4}


def test_patch_accepts_zero_quantity():
    assert ProductPatch.model_validate({"quantity": 0}).model_dump(exclude_unset=True) == {"quantity": 0}


def test_patch_empty_body_is_rejected():
    with pytest.raises(ValidationError):
        ProductPatch.model_validate({})


@pytest.mark.parametrize("field", list(VALID))
def test_patch_explicit_null_is_rejected(field):
    assert _bad_fields(ProductPatch, {field: None}) == {field}


@pytest.mark.parametrize("field,value", [
    ("product_name", "  "), ("unit_price", 0), ("unit_price", 1.234), ("quantity", -1),
    ("reorder_level", "2"),
])
def test_patch_applies_the_same_field_rules(field, value):
    assert _bad_fields(ProductPatch, {field: value}) == {field}


def test_patch_strips_text():
    assert ProductPatch.model_validate({"category": "  Audio "}).category == "Audio"


@pytest.mark.parametrize("model", [SellRequest, RestockRequest])
def test_sell_and_restock_quantity(model):
    assert model.model_validate({"quantity": 1}).quantity == 1
    for bad in (0, -3, "2", 2.5, True, None):
        assert _bad_fields(model, {"quantity": bad}) == {"quantity"}
    assert _bad_fields(model, {}) == {"quantity"}
    assert _bad_fields(model, {"quantity": 1, "extra": 1}) == {"extra"}


def test_response_models():
    s = SellResponse(product_id="a", sold_quantity=3, remaining_quantity=12, total_amount=Decimal("2400.00"))
    assert s.total_amount == 2400.0
    r = RestockResponse(product_id="a", added_quantity=10, new_quantity=25)
    assert r.model_dump() == {"product_id": "a", "added_quantity": 10, "new_quantity": 25}


# --- Step 8: routes ---------------------------------------------------------


def test_post_creates(client, data_file):
    r = client.post("/products", json=VALID)
    assert r.status_code == 201
    body = r.json()
    assert len(body["product_id"]) == 22
    assert {k: body[k] for k in VALID} == {**VALID, "unit_price": 2200.0}
    assert client.get(f"/products/{body['product_id']}").status_code == 200
    assert len(_raw_rows(data_file)) == 4


def test_post_keeps_decimal_price_exact(client, data_file):
    client.post("/products", json={**VALID, "unit_price": 99.99})
    assert _raw_rows(data_file)[-1]["unit_price"] == "99.99"
    assert client.get("/products").json()[-1]["unit_price"] == 99.99


def test_post_invalid_is_422_and_saves_nothing(client, data_file):
    before = data_file.read_bytes()
    for bad in ({**VALID, "unit_price": 0}, {**VALID, "product_id": "x"}, {"product_name": "x"}, {}):
        r = client.post("/products", json=bad)
        assert r.status_code == 422 and "detail" in r.json()
    assert data_file.read_bytes() == before


def test_put_replaces(client, data_file):
    new = {"product_name": "Keyboard Pro", "category": "Input", "unit_price": 1200.5,
           "quantity": 2, "reorder_level": 1}
    r = client.put(f"/products/{KEYBOARD_ID}", json=new)
    assert r.status_code == 200
    assert r.json() == {"product_id": KEYBOARD_ID, **new}
    assert _raw_rows(data_file)[0]["unit_price"] == "1200.5"


def test_put_missing_field_is_422(client):
    assert client.put(f"/products/{KEYBOARD_ID}", json={"product_name": "x"}).status_code == 422


def test_patch_updates_only_supplied_fields(client):
    r = client.patch(f"/products/{KEYBOARD_ID}", json={"unit_price": 900, "reorder_level": 7})
    assert r.status_code == 200
    assert r.json() == {"product_id": KEYBOARD_ID, "product_name": "Keyboard", "category": "Accessories",
                        "unit_price": 900.0, "quantity": 15, "reorder_level": 7}


def test_patch_empty_body_is_422(client):
    assert client.patch(f"/products/{KEYBOARD_ID}", json={}).status_code == 422


def test_delete_returns_204_with_no_body(client):
    # Keyboard has stock; zero it first (the delete-only-at-zero rule is step 9).
    client.patch(f"/products/{KEYBOARD_ID}", json={"quantity": 0})
    r = client.delete(f"/products/{KEYBOARD_ID}")
    assert r.status_code == 204 and r.content == b""
    assert client.get(f"/products/{KEYBOARD_ID}").status_code == 404


def test_sell_response(client, data_file):
    r = client.post(f"/products/{KEYBOARD_ID}/sell", json={"quantity": 3})
    assert r.status_code == 200
    assert r.json() == {"product_id": KEYBOARD_ID, "sold_quantity": 3,
                        "remaining_quantity": 12, "total_amount": 2400.0}
    assert _raw_rows(data_file)[0]["quantity"] == "12"


def test_restock_response(client, data_file):
    r = client.post(f"/products/{KEYBOARD_ID}/restock", json={"quantity": 10})
    assert r.status_code == 200
    assert r.json() == {"product_id": KEYBOARD_ID, "added_quantity": 10, "new_quantity": 25}
    assert _raw_rows(data_file)[0]["quantity"] == "25"


@pytest.mark.parametrize("method,path,body", [
    ("put", "/products/nope", VALID),
    ("patch", "/products/nope", {"quantity": 1}),
    ("delete", "/products/nope", None),
    ("post", "/products/nope/sell", {"quantity": 1}),
    ("post", "/products/nope/restock", {"quantity": 1}),
])
def test_missing_product_is_404(client, data_file, method, path, body):
    before = data_file.read_bytes()
    r = client.request(method, path, json=body)
    assert r.status_code == 404 and r.json() == {"detail": "Product not found"}
    assert data_file.read_bytes() == before


@pytest.mark.parametrize("action", ["sell", "restock"])
@pytest.mark.parametrize("bad", [0, -1, "2", 1.5])
def test_sell_restock_invalid_quantity_is_422(client, data_file, action, bad):
    before = data_file.read_bytes()
    assert client.post(f"/products/{KEYBOARD_ID}/{action}", json={"quantity": bad}).status_code == 422
    assert data_file.read_bytes() == before


def test_sell_more_than_stock_is_409_and_unchanged(client, data_file):
    before = data_file.read_bytes()
    r = client.post(f"/products/{KEYBOARD_ID}/sell", json={"quantity": 16})
    assert r.status_code == 409 and "detail" in r.json()
    assert data_file.read_bytes() == before


def test_favicon(client):
    r = client.get("/favicon.ico")
    assert r.status_code == 200 and r.headers["content-type"] == "image/x-icon"


def test_docs_page_and_openapi(client):
    assert client.get("/docs").status_code == 200
    paths = client.get("/openapi.json").json()["paths"]
    assert set(paths) == {"/products", "/products/{product_id}",
                          "/products/{product_id}/sell", "/products/{product_id}/restock"}


# --- Steps 9-10: business rules (one group per rule, each checking its error code)

MOUSE_ID = "7fBWL_PQEfGhEmjGrMtqfQ"


# Rule 8: duplicate product_name is 409 on POST, PUT and PATCH.

@pytest.mark.parametrize("name", ["Keyboard", "keyboard", "KEYBOARD"])
def test_post_duplicate_name_is_409_and_unchanged(client, data_file, name):
    before = data_file.read_bytes()
    r = client.post("/products", json={**VALID, "product_name": name})
    assert r.status_code == 409 and "detail" in r.json()
    assert data_file.read_bytes() == before


def test_post_duplicate_name_ignores_surrounding_spaces(client):
    assert client.post("/products", json={**VALID, "product_name": "  keyboard "}).status_code == 409


def test_put_duplicate_of_other_product_is_409_and_unchanged(client, data_file):
    before = data_file.read_bytes()
    r = client.put(f"/products/{MOUSE_ID}", json={**VALID, "product_name": "KEYBOARD"})
    assert r.status_code == 409
    assert data_file.read_bytes() == before


def test_put_may_keep_own_name_or_change_only_its_case(client):
    assert client.put(f"/products/{KEYBOARD_ID}", json={**VALID, "product_name": "Keyboard"}).status_code == 200
    r = client.put(f"/products/{KEYBOARD_ID}", json={**VALID, "product_name": "KEYBOARD"})
    assert r.status_code == 200 and r.json()["product_name"] == "KEYBOARD"


def test_patch_duplicate_of_other_product_is_409_and_unchanged(client, data_file):
    before = data_file.read_bytes()
    r = client.patch(f"/products/{MOUSE_ID}", json={"product_name": "keyboard"})
    assert r.status_code == 409
    assert data_file.read_bytes() == before


def test_patch_may_keep_own_name_or_change_only_its_case(client):
    assert client.patch(f"/products/{KEYBOARD_ID}", json={"product_name": "Keyboard"}).status_code == 200
    assert client.patch(f"/products/{KEYBOARD_ID}", json={"product_name": "keyBoard"}).status_code == 200


def test_patch_without_name_is_not_checked_for_duplicates(client):
    assert client.patch(f"/products/{KEYBOARD_ID}", json={"quantity": 1}).status_code == 200


def test_renamed_product_frees_its_old_name(client):
    assert client.patch(f"/products/{KEYBOARD_ID}", json={"product_name": "Keypad"}).status_code == 200
    assert client.post("/products", json={**VALID, "product_name": "Keyboard"}).status_code == 201


# Rule 10: a sale above stock is 409 and leaves the CSV unchanged.

def test_sell_exactly_all_stock_is_allowed(client):
    r = client.post(f"/products/{KEYBOARD_ID}/sell", json={"quantity": 15})
    assert r.status_code == 200 and r.json()["remaining_quantity"] == 0


def test_sell_one_more_than_stock_is_409(client, data_file):
    client.post(f"/products/{KEYBOARD_ID}/sell", json={"quantity": 15})
    before = data_file.read_bytes()
    r = client.post(f"/products/{KEYBOARD_ID}/sell", json={"quantity": 1})
    assert r.status_code == 409
    assert data_file.read_bytes() == before


# Rule 11: restock adds to stock, it does not replace it.

def test_restock_adds_and_accumulates(client):
    assert client.post(f"/products/{MOUSE_ID}/restock", json={"quantity": 6}).json()["new_quantity"] == 10
    assert client.post(f"/products/{MOUSE_ID}/restock", json={"quantity": 1}).json()["new_quantity"] == 11
    assert client.get(f"/products/{MOUSE_ID}").json()["quantity"] == 11


# Rule 12: DELETE only at quantity 0, otherwise 409.

def test_delete_with_stock_is_409_and_unchanged(client, data_file):
    before = data_file.read_bytes()
    r = client.delete(f"/products/{KEYBOARD_ID}")
    assert r.status_code == 409 and "detail" in r.json()
    assert data_file.read_bytes() == before


def test_delete_after_selling_everything_works(client):
    client.post(f"/products/{MOUSE_ID}/sell", json={"quantity": 4})
    assert client.delete(f"/products/{MOUSE_ID}").status_code == 204


def test_delete_missing_is_404_not_409(client):
    assert client.delete("/products/nope").status_code == 404


# Rules 4 and 13: stock can never become negative.

def test_stock_never_goes_negative(client):
    assert client.patch(f"/products/{KEYBOARD_ID}", json={"quantity": -1}).status_code == 422
    assert client.put(f"/products/{KEYBOARD_ID}", json={**VALID, "product_name": "K", "quantity": -1}).status_code == 422
    assert client.post(f"/products/{KEYBOARD_ID}/sell", json={"quantity": 100}).status_code == 409
    assert client.get(f"/products/{KEYBOARD_ID}").json()["quantity"] == 15


def test_put_and_patch_may_set_quantity_directly(client):
    assert client.patch(f"/products/{KEYBOARD_ID}", json={"quantity": 0}).json()["quantity"] == 0
    r = client.put(f"/products/{KEYBOARD_ID}", json={**VALID, "product_name": "Keyboard", "quantity": 40})
    assert r.json()["quantity"] == 40
