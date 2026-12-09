"""FastAPI application entry point; API routes and request handling belong here."""

import logging
import re
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException, Request, Response, status
from fastapi.exceptions import RequestValidationError
from fastapi.openapi.docs import get_swagger_ui_html, get_swagger_ui_oauth2_redirect_html
from fastapi.responses import FileResponse, JSONResponse
from pydantic import AfterValidator, BaseModel, ConfigDict, Field, field_validator
from starlette.exceptions import HTTPException as StarletteHTTPException

from app import enrollment_service as service

FAVICON_PATH = Path(__file__).resolve().parent.parent / "favicon.ico"

logger = logging.getLogger(__name__)

# --- Pydantic schemas -------------------------------------------------------
# Field-level checks only. Course, status and fee-vs-course rules are business
# rules and live in app/enrollment_service.py.

_EMAIL_RE = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


def _not_blank(value: str) -> str:
    if not value.strip():
        raise ValueError("must not be empty")
    return value


def _valid_email(value: str) -> str:
    if not _EMAIL_RE.fullmatch(value):
        raise ValueError("must be a valid email address")
    return value


# Rules 1 and 2: length limits. Python's csv reader rejects any field over
# 131,072 characters, so without a limit one oversized value, once saved,
# would make the whole CSV unreadable.
NAME_MAX_LENGTH = 100
EMAIL_MAX_LENGTH = 254  # the practical maximum for an email address

StudentName = Annotated[str, Field(max_length=NAME_MAX_LENGTH), AfterValidator(_not_blank)]
Email = Annotated[str, Field(max_length=EMAIL_MAX_LENGTH), AfterValidator(_valid_email)]
# strict: reject strings like "5000", floats and booleans; JSON integers only.
FeePaid = Annotated[int, Field(ge=0, strict=True)]


# Rule 11: each request schema sets extra="forbid", so a field it does not
# define, such as a misspelled "Status", is rejected with 422 instead of
# being silently ignored.
class EnrollmentCreate(BaseModel):
    """POST body. The API sets enrollment_id and status; they are not accepted here."""

    model_config = ConfigDict(extra="forbid")

    student_name: StudentName
    email: Email
    course: str
    fee_paid: FeePaid


class EnrollmentReplace(BaseModel):
    """PUT body: every editable field is required."""

    model_config = ConfigDict(extra="forbid")

    student_name: StudentName
    email: Email
    course: str
    fee_paid: FeePaid
    status: str


class EnrollmentPatch(BaseModel):
    """PATCH body: every field is optional, but a field that is sent cannot be null."""

    model_config = ConfigDict(extra="forbid")

    student_name: StudentName | None = None
    email: Email | None = None
    course: str | None = None
    fee_paid: FeePaid | None = None
    status: str | None = None

    # Runs only for fields that were sent (defaults are not validated), so an
    # omitted field stays unset while an explicit null is rejected on that field.
    @field_validator("*", mode="before")
    @classmethod
    def _no_explicit_nulls(cls, value):
        if value is None:
            raise ValueError("cannot be null")
        return value


class Enrollment(BaseModel):
    """Response body: a full enrollment record."""

    enrollment_id: str
    student_name: str
    email: str
    course: str
    fee_paid: int
    status: str


class EnrollmentList(BaseModel):
    """Response body for GET /enrollments: the matches, how many, and a readable summary."""

    count: int
    items: list[Enrollment]
    message: str


class ErrorItem(BaseModel):
    """One problem with one field. `field` is "body" for the request body as a whole."""

    field: str
    message: str


class ErrorResponse(BaseModel):
    """Every error response (rule 13): a readable sentence, plus the fields involved."""

    detail: str
    errors: list[ErrorItem] = []


def _list_message(count: int, filtered: bool) -> str:
    if count == 0:
        return "No enrollments match the filters" if filtered else "No enrollments found"
    return f"{count} enrollment{'' if count == 1 else 's'} found"


# --- App and error mapping --------------------------------------------------

app = FastAPI(title="Student Enrollment API", docs_url=None)


@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    if not FAVICON_PATH.is_file():
        raise HTTPException(status_code=404, detail="favicon.ico not found")
    return FileResponse(FAVICON_PATH, media_type="image/x-icon")


@app.get("/docs", include_in_schema=False)
def swagger_docs():
    return get_swagger_ui_html(
        openapi_url=app.openapi_url,
        title=f"{app.title} - Swagger UI",
        swagger_favicon_url="/favicon.ico?v=3",
        oauth2_redirect_url=app.swagger_ui_oauth2_redirect_url,
        swagger_ui_parameters=app.swagger_ui_parameters,
    )


@app.get("/docs/oauth2-redirect", include_in_schema=False)
def swagger_ui_redirect():
    return get_swagger_ui_oauth2_redirect_html()


# --- Error responses (rule 13) ----------------------------------------------
# Every error has the same shape: `detail` is one readable sentence and
# `errors` lists the fields involved (empty when no field is to blame).
# Submitted values are never echoed back.


def _error(status_code: int, detail: str, errors: list[dict] | None = None, headers=None) -> JSONResponse:
    body = ErrorResponse(detail=detail, errors=errors or []).model_dump()
    return JSONResponse(status_code=status_code, content=body, headers=headers)


def _field_error(status_code: int, exc: service.FieldError) -> JSONResponse:
    return _error(status_code, str(exc), [{"field": exc.field, "message": exc.message}])


# Pydantic error type -> plain-English message. Types not listed fall back to
# Pydantic's own message, minus its "Value error, " prefix.
_VALIDATION_MESSAGES = {
    "missing": lambda ctx: "is required",
    "extra_forbidden": lambda ctx: "is not an accepted field",
    "int_type": lambda ctx: "must be a whole number",
    "int_parsing": lambda ctx: "must be a whole number",
    "int_from_float": lambda ctx: "must be a whole number",
    "greater_than_equal": lambda ctx: f"must be {ctx['ge']} or more",
    "string_type": lambda ctx: "must be text",
    "string_too_long": lambda ctx: f"must be at most {ctx['max_length']} characters",
    "model_attributes_type": lambda ctx: "must be a JSON object",
    "dict_type": lambda ctx: "must be a JSON object",
    "json_invalid": lambda ctx: "is not valid JSON",
}


def _readable(error: dict) -> dict:
    loc = error["loc"]
    # loc is ("body", "<field>") for a field, ("body",) or ("body", <position>)
    # for the body as a whole (missing body, invalid JSON).
    field = loc[1] if len(loc) > 1 and isinstance(loc[1], str) else "body"
    describe = _VALIDATION_MESSAGES.get(error["type"])
    message = describe(error.get("ctx") or {}) if describe else error["msg"].removeprefix("Value error, ")
    return {"field": field, "message": message}


def _sentence(item: dict) -> str:
    return f"Request body {item['message']}" if item["field"] == "body" else f"{item['field']} {item['message']}"


@app.exception_handler(RequestValidationError)
def _validation_error(request: Request, exc: RequestValidationError):
    errors = [_readable(e) for e in exc.errors()]
    if len(errors) == 1:
        detail = _sentence(errors[0])
    else:
        detail = f"{len(errors)} problems with the request: " + "; ".join(_sentence(e) for e in errors)
    return _error(422, detail, errors)


@app.exception_handler(StarletteHTTPException)
def _http_error(request: Request, exc: StarletteHTTPException):
    # Unknown URLs (404), wrong methods (405) and HTTPException raised in routes.
    return _error(exc.status_code, str(exc.detail), headers=getattr(exc, "headers", None))


@app.exception_handler(service.EnrollmentNotFound)
def _not_found(request: Request, exc: service.EnrollmentNotFound):
    return _error(404, f"Enrollment {exc} not found")


@app.exception_handler(service.DuplicateEmail)
def _duplicate_email(request: Request, exc: service.DuplicateEmail):
    return _field_error(409, exc)


@app.exception_handler(service.RuleViolation)
def _rule_violation(request: Request, exc: service.RuleViolation):
    return _field_error(422, exc)


@app.exception_handler(service.StorageError)
def _storage_error(request: Request, exc: service.StorageError):
    # The underlying message can include file paths, so it is logged on the
    # server, with its traceback, and not sent to clients.
    logger.error("Enrollment storage failed on %s %s", request.method, request.url.path, exc_info=exc)
    return _error(500, "Enrollment storage is unavailable")


# --- Routes -----------------------------------------------------------------
# Plain `def` routes: FastAPI runs them in a thread pool, and the service's
# lock keeps concurrent CSV access safe.


def _doc(description: str, detail: str, errors: list[dict] | None = None) -> dict:
    """An OpenAPI error response using ErrorResponse, with one example."""
    example = {"detail": detail, "errors": errors or []}
    return {"model": ErrorResponse, "description": description, "content": {"application/json": {"example": example}}}


_404 = {404: _doc("No enrollment has this ID", "Enrollment GMM8jvLWEfGfrmjGrMtqfQ not found")}
_409 = {409: _doc(
    "The email belongs to another enrollment",
    "email is already used by another enrollment",
    [{"field": "email", "message": "is already used by another enrollment"}],
)}
_422 = {422: _doc(
    "The body failed a field check or a business rule",
    "2 problems with the request: email must be a valid email address; fee_paid must be a whole number",
    [
        {"field": "email", "message": "must be a valid email address"},
        {"field": "fee_paid", "message": "must be a whole number"},
    ],
)}
_500 = {500: _doc("The CSV store could not be read or written", "Enrollment storage is unavailable")}


def _openapi():
    """FastAPI's schema, with its automatic 422 model swapped for ErrorResponse.

    FastAPI documents a 422 HTTPValidationError on every route with parameters,
    but the validation handler above always answers with ErrorResponse.
    """
    if app.openapi_schema is None:
        from fastapi.openapi.utils import get_openapi

        spec = get_openapi(title=app.title, version=app.version, routes=app.routes)
        error_ref = {"$ref": "#/components/schemas/ErrorResponse"}
        for operation in (op for ops in spec["paths"].values() for op in ops.values()):
            content = operation.get("responses", {}).get("422", {}).get("content", {}).get("application/json")
            if content and content.get("schema", {}).get("$ref", "").endswith("/HTTPValidationError"):
                content["schema"] = error_ref
        schemas = spec["components"]["schemas"]
        schemas.pop("HTTPValidationError", None)
        schemas.pop("ValidationError", None)
        app.openapi_schema = spec
    return app.openapi_schema


app.openapi = _openapi


@app.get("/enrollments", response_model=EnrollmentList, responses={**_500})
def list_enrollments(course: str | None = None, status: str | None = None, search: str | None = None):
    # Rule 12: an empty result is still 200; the message says nothing matched.
    items = service.list_enrollments(course=course, status=status, search=search)
    filtered = any(value is not None for value in (course, status, search))
    return {"count": len(items), "items": items, "message": _list_message(len(items), filtered)}


@app.get("/enrollments/{enrollment_id}", response_model=Enrollment, responses={**_404, **_500})
def get_enrollment(enrollment_id: str):
    return service.get_enrollment(enrollment_id)


@app.post(
    "/enrollments",
    response_model=Enrollment,
    status_code=status.HTTP_201_CREATED,
    responses={**_409, **_422, **_500},
)
def create_enrollment(body: EnrollmentCreate):
    return service.create_enrollment(body.model_dump())


@app.put("/enrollments/{enrollment_id}", response_model=Enrollment, responses={**_404, **_409, **_422, **_500})
def replace_enrollment(enrollment_id: str, body: EnrollmentReplace):
    return service.replace_enrollment(enrollment_id, body.model_dump())


@app.patch("/enrollments/{enrollment_id}", response_model=Enrollment, responses={**_404, **_409, **_422, **_500})
def patch_enrollment(enrollment_id: str, body: EnrollmentPatch):
    return service.patch_enrollment(enrollment_id, body.model_dump(exclude_unset=True))


@app.delete("/enrollments/{enrollment_id}", status_code=status.HTTP_204_NO_CONTENT, responses={**_404, **_500})
def delete_enrollment(enrollment_id: str):
    service.delete_enrollment(enrollment_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)