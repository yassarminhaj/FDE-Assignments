# Change Log: API and Business Rules

Changes to the meaning of `api-business-rules.md` made after implementation
started. The rules doc always holds the current rules; this log records what
changed, why, and what it affected. Newest entry first.

Types:

- **Correction**: the rule was wrong or incomplete before go-live.
- **Clarification**: the rule was ambiguous; the meaning is now pinned down.
- **CR**: a change request after go-live.

Typo fixes and rewording that keeps the meaning are not logged.

---

## 2026-12-08: Readable error responses with one shape

- **Type:** Correction (from UAT)
- **Rules changed:** 13 (new); "Error responses" section
- **Decided by:** project owner
- **Before:** Errors used FastAPI's standard shape, which differed by cause.
  Business-rule errors had a readable `detail` string. Field-check errors had
  `detail` as a list of raw Pydantic entries (`type`, `loc`, `msg`, `input`,
  `ctx`), with prefixes such as "Value error, ", and echoed the submitted
  value back, in full even for oversized input. UAT found the `422` on PUT and
  PATCH unreadable.
- **After:** Every error is `{"detail": "<sentence>", "errors": [{"field",
  "message"}]}`. Field-check messages are plain English ("is required", "must
  be a whole number", "must be at most 100 characters"); business-rule errors
  name their field; several problems are listed in one sentence. Submitted
  values are never echoed. Swagger documents `ErrorResponse`, with an
  example, for every error code on every route.
- **Why:** UAT comment 2: the `422` response was not readable. Chosen over
  only tidying the messages, so every error has the same shape before go-live.
- **Impact:**
  - `app/main.py`: `ErrorItem` and `ErrorResponse` models; handlers for
    request validation and HTTP errors (unknown URL, wrong method); all
    handlers build the response through one helper; OpenAPI's automatic `422`
    model replaced by `ErrorResponse`. The PATCH "cannot be null" check now
    runs per field, so the error names the null field.
  - `app/enrollment_service.py`: `RuleViolation` and `DuplicateEmail` carry a
    `field` and a `message`; the duplicate-email message no longer repeats the
    email.
  - Tests: rule 11 and storage-failure tests read the new shape; rule 1 and
    2a API tests now check the message; new tests for each message, several
    problems at once, invalid JSON, missing body, null in PATCH, no echo,
    field names on business-rule errors, unknown routes, and the OpenAPI
    schema.
  - Clients: breaking change; `detail` is always a string, and field-level
    errors move to `errors`.
  - No data change.

## 2026-12-08: List response includes a count and a "no records" message

- **Type:** Correction (from UAT)
- **Rules changed:** 12 (new); operation 1 now describes the response shape
- **Decided by:** project owner
- **Before:** `GET /enrollments` returned a bare JSON list. When nothing
  matched, the response was `200 []`, which UAT read as "null" with no
  explanation, unlike `GET /enrollments/{id}`, which says the record was not
  found.
- **After:** The response is an object with `count`, `items`, and `message`.
  An empty result is still `200`, with `count` 0, `items` `[]`, and a message
  such as `No enrollments match the filters`. A `404` was considered and
  rejected: a search that finds nothing has still succeeded, and a `404` would
  look the same as a wrong URL.
- **Why:** UAT comment 1: an empty result gave no readable answer.
- **Impact:**
  - `app/main.py`: new `EnrollmentList` response model; the list route builds
    the message. The service's `list_enrollments` is unchanged.
  - Plan Step 8: the list route returns the new object.
  - Tests: route tests for the list now read `items`; new tests for `count`
    and each message.
  - Clients: breaking change; read the records from `items` instead of the
    top-level list.
  - No data change.

## 2026-12-08: Request bodies reject unknown fields

- **Type:** Correction
- **Rules changed:** 11 (new); operations 3 and 4 now refer to it
- **Decided by:** project owner
- **Before:** The rules did not say what happens to a field an operation does
  not accept, and such fields were silently ignored. A `PATCH` with a
  misspelled `{"Status": "Cancelled"}` returned `200` and changed nothing;
  `status` in a `POST` body and `enrollment_id` in a `PUT` body were dropped
  without notice.
- **After:** A `POST` body may contain only `student_name`, `email`, `course`
  and `fee_paid`; a `PUT` or `PATCH` body may also contain `status`. Any other
  field is rejected with `422`, and the error names the field.
- **Why:** A misspelled field name made a `PATCH` succeed without doing
  anything, so the client believed the change was saved.
- **Impact:**
  - `app/main.py`: `extra="forbid"` on `EnrollmentCreate`, `EnrollmentReplace`
    and `EnrollmentPatch`. The OpenAPI schema now marks them
    `additionalProperties: false`.
  - Plan Step 7: the schemas now reject unknown fields.
  - Tests: `test_create_schema_has_no_status_field`, which expected `status` to
    be dropped, is replaced by `test_create_schema_rejects_status`; new
    `test_schemas_reject_unknown_fields` and
    `test_api_rule11_unknown_field_422`.
  - Clients: a record from `GET` can no longer be sent back as-is in a `PUT`;
    `enrollment_id` must be removed first.
  - No data change.
  - Fix journal entry 9.

## 2026-12-08: Length limits on student_name and email

- **Type:** Correction
- **Rules changed:** 1, 2
- **Decided by:** project owner
- **Before:** `student_name` and `email` had no length limit.
- **After:** `student_name` is at most 100 characters and `email` at most 254.
  Longer values are rejected with `422`.
- **Why:** Python's `csv` reader rejects any field over 131,072 characters, but
  the writer does not. One request with an oversized name or email was saved
  (`201`), and after that every request, including `DELETE`, failed with `500`
  until the CSV was edited by hand.
- **Impact:**
  - `app/main.py`: `max_length` on the `StudentName` and `Email` types, which
    all three request schemas use.
  - Plan Step 7: the field-level checks now list the limits.
  - Tests: too-long values added to `INVALID_FIELD_VALUES`; new
    `test_schema_limits_match_rules_doc`,
    `test_name_and_email_at_max_length_are_allowed` and
    `test_api_rules1_2_oversized_text_422`;
    `test_sample_csv_follows_business_rules` checks the limits on the real CSV.
  - Existing data is within the limits; no data change.
  - Fix journal entry 8.

## 2026-12-08: New enrollments always start Active; Completed is set by the user

- **Type:** Correction
- **Rules changed:** 5, 6, 7
- **Decided by:** project owner
- **Before:** A new enrollment started `Completed` if created with the full
  fee. Status followed the fee automatically: reaching the full fee made it
  `Completed`, and dropping below the full fee made a `Completed` enrollment
  `Active`.
- **After:** A new enrollment always starts `Active`, even with the full fee.
  Status never changes automatically; only a `PUT` or `PATCH` that sets
  `status` changes it. `Completed` still requires the full fee: any request
  whose result is `Completed` with a partial fee is rejected with `422`,
  including lowering the fee or changing the course on a `Completed`
  enrollment without also changing its status.
- **Why:** Marking an enrollment `Completed` should be an explicit user
  action, not a side effect of a fee update.
- **Impact:**
  - Rule 5: `Active` now means "not yet marked `Completed`", with any fee
    from 0 to the full fee (previously "has not yet paid").
  - Plan Step 9 rewritten to match.
  - `create_enrollment` already always set `Active`; no code change needed.
  - Added test `test_create_with_full_fee_still_starts_active`.
  - `test_sample_csv_follows_business_rules` now checks only that a
    `Completed` row has the full fee.
