VERDICT: PASS WITH FIXES

| id | severity | where | problem | evidence | fix |
|---|---|---|---|---|---|
| F1 | minor | `docs/designs/private-work-guard.md`, "Privacy corpus" paragraph (line ~31) | Doc says a target whose resolved path equals "a registered path locator" is skipped. Code skips only locators of registered projects that have at least one `project_items` row; a registered project with no scanned items is still read from its symlink. Doc predates the follow-up fix and was not updated. | `privacy.py::_registered_locator_dirs` has `registered_at IS NOT NULL AND EXISTS (SELECT 1 FROM project_items ...)`; commit `ef47404` added that clause and `test_privacy_check_scans_registered_reference_with_no_items`, but did not touch the doc. | Add "of a registered consumer project that has scanned items" after "registered path locator" (and mirror it in the revision note). |

Open: 1 minor (F1), 0 major, 0 blocking.

Verification (scratch `CHANCHI_DB`/`CHANCHI_SYNC` only):
- `CHANCHI_DB=<scratch>/scratch.db CHANCHI_SYNC=<scratch>/sync uv run pytest -q tests/test_privacy_check.py tests/test_projects.py` → `84 passed in 9.03s`.
- New tests run against the pre-fix tree (extracted `main`, new test files copied in): 5 of 7 new tests fail (`corpus_empty` instead of findings, and linked-worktree path stored instead of main path); the 2 negative-only cases pass as expected. Confirms the tests fail without the fix.
- Read-only review of `privacy.py`, `projects.py`, `inventory.walk`, `items.content_hash`, `_read_item` and CLI output: no writes to DB/target, no `inventory.scan`, no link followed inside a target, and findings/warnings contain only generic text plus hashed `match_sha256`. All `detect()`/`identify()` callers reviewed; only the intended path value changes.
