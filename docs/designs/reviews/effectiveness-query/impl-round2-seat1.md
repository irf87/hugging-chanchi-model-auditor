VERDICT: PASS

## Round-1 Findings Re-check
- **F1 (major) — RESOLVED**: `src/chanchi/scoring.py:196-214,227-243` keeps the full `records` population for `prior_for(...)` and passes `(selected, records)` to `_dimension_stats`, using `population` for dimension priors while narrowing only `selected`. Re-verified on a scratch DB (`docs`/`low`, `accepted` 100 vs `rejected` + high `hallucination` 0): unfiltered `stats --by task-type`, filtered `stats --by task-type --spec agy:gemini-3.8-flash-high:high --task-type docs`, and `recommend` all report `prior=50.0, smoothed_score=62.5`; `stats --by dimension` (`honesty`) matches unfiltered `prior=95.5, smoothed_score=96.62` with `--spec` and `--task-type`.
- **F2 (minor) — RESOLVED**: `tests/test_scoring.py:190-222` (`test_filtered_rows_keep_unfiltered_prior_and_smoothed_score`) and `tests/test_cli.py:117-160` (`test_stats_filter_keeps_population_prior`) add mixed-score prior-invariance assertions for `--by task-type` and `--by dimension`, plus executor-only guard assertions for `--role planner --task-type docs` and `--role human --spec x:y`.

## New Findings

| id | severity (blocking/major/minor) | where | problem | evidence | fix |
|---|---|---|---|---|---|
| — | — | — | No new findings in `e79ae70..4e2ad6e`. | — | — |

## Verification Summary
- `uv run pytest -q`: `1110 passed` (2 new tests in `tests/test_scoring.py` and `tests/test_cli.py`).
- `chanchi privacy check`: `ok: true`, 0 leaks; no home path or real project name in `e79ae70..4e2ad6e`.

## Open Counts
- Blocking: 0
- Major: 0
- Minor: 0
- Total: 0
