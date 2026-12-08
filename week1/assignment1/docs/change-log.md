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
