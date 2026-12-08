"""FastAPI application entry point; API routes and request handling belong here."""

import logging
import re
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException, Request, Response, status
from fastapi.openapi.docs import get_swagger_ui_html, get_swagger_ui_oauth2_redirect_html
from fastapi.responses import FileResponse, JSONResponse
from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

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

    @model_validator(mode="after")
    def _no_explicit_nulls(self):
        nulls = [name for name in self.model_fields_set if getattr(self, name) is None]
        if nulls:
            raise ValueError(f"fields cannot be null: {', '.join(sorted(nulls))}")
        return self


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


@app.exception_handler(service.EnrollmentNotFound)
def _not_found(request: Request, exc: service.EnrollmentNotFound):
    return JSONResponse(status_code=404, content={"detail": f"Enrollment {exc} not found"})


@app.exception_handler(service.DuplicateEmail)
def _duplicate_email(request: Request, exc: service.DuplicateEmail):
    return JSONResponse(status_code=409, content={"detail": str(exc)})


@app.exception_handler(service.RuleViolation)
def _rule_violation(request: Request, exc: service.RuleViolation):
    return JSONResponse(status_code=422, content={"detail": str(exc)})


@app.exception_handler(service.StorageError)
def _storage_error(request: Request, exc: service.StorageError):
    # The underlying message can include file paths, so it is logged on the
    # server, with its traceback, and not sent to clients.
    logger.error("Enrollment storage failed on %s %s", request.method, request.url.path, exc_info=exc)
    return JSONResponse(status_code=500, content={"detail": "Enrollment storage is unavailable"})


# --- Routes -----------------------------------------------------------------
# Plain `def` routes: FastAPI runs them in a thread pool, and the service's
# lock keeps concurrent CSV access safe.


@app.get("/enrollments", response_model=EnrollmentList)
def list_enrollments(course: str | None = None, status: str | None = None, search: str | None = None):
    # Rule 12: an empty result is still 200; the message says nothing matched.
    items = service.list_enrollments(course=course, status=status, search=search)
    filtered = any(value is not None for value in (course, status, search))
    return {"count": len(items), "items": items, "message": _list_message(len(items), filtered)}


@app.get("/enrollments/{enrollment_id}", response_model=Enrollment)
def get_enrollment(enrollment_id: str):
    return service.get_enrollment(enrollment_id)


@app.post("/enrollments", response_model=Enrollment, status_code=status.HTTP_201_CREATED)
def create_enrollment(body: EnrollmentCreate):
    return service.create_enrollment(body.model_dump())


@app.put("/enrollments/{enrollment_id}", response_model=Enrollment)
def replace_enrollment(enrollment_id: str, body: EnrollmentReplace):
    return service.replace_enrollment(enrollment_id, body.model_dump())


@app.patch("/enrollments/{enrollment_id}", response_model=Enrollment)
def patch_enrollment(enrollment_id: str, body: EnrollmentPatch):
    return service.patch_enrollment(enrollment_id, body.model_dump(exclude_unset=True))


@app.delete("/enrollments/{enrollment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_enrollment(enrollment_id: str):
    service.delete_enrollment(enrollment_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
