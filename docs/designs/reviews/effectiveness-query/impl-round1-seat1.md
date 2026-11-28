VERDICT: PASS WITH FIXES

| id | severity (blocking/major/minor) | where | problem | evidence | fix |
|---|---|---|---|---|---|
| F1 | major | `src/chanchi/scoring.py:196-213,226-234` | `_executor_stats` overwrites `records` with the `--spec`/`--task-type` filtered subset before calling `prior_for` and `_dimension_stats`. With `--spec`, the Bayesian prior collapses to that model's own scores (`smoothed_score == mean_score` for single-spec queries even at `n=1`), disagreeing with unfiltered `stats` and `recommend`. | Scratch DB (`docs`/`low`: `agy:gemini-3.8-flash-high:high` `accepted` score 100 `n=1`; `claude:sonnet:medium` `rejected` + high `hallucination` score 0 `n=1`): unfiltered `stats --by task-type` and `recommend` report `prior=50.0, smoothed_score=62.5`, while `stats --by task-type --spec agy:gemini-3.8-flash-high:high --task-type docs` reports `prior=100.0, smoothed_score=100.0`; `stats --by dimension` (`honesty`) shifts from `prior=95.5, smoothed_score=96.62` unfiltered to `100.0`/`100.0` with `--spec`. | Keep `all_records = executor_records(...)` for priors and filter a separate `filtered` list for grouping; call `prior_for(all_records, entry.get("task_type") or task_type, entry.get("complexity"))` and pass population `prior_records` (unfiltered by `spec`) to `_dimension_stats`. Add a mixed-score regression test asserting filtered `prior`/`smoothed_score` match unfiltered `stats`. |
| F2 | minor | `tests/test_scoring.py:166-187`, `tests/test_cli.py:80-114` | Executor-only guard is tested only with `role="planner"` + `spec`, not with `task_type` or `role="human"`, and all test sessions score 100 so the prior-collapse bug went undetected. | `test_executor_stats_filter_by_spec_and_task_type` and `test_stats_and_recommend_rating_lookup` pass only `accepted` sessions without incidents and only test `role="planner"` with `--spec`. | Add assertions for `--role planner --task-type docs`, `--role human --spec ...`, and mixed-score prior invariance. |

## Verification Summary
- All six edits from `S1-brief.md` are present in `e79ae70` (8 files): `skill-chanchi-model-selection/SKILL.md` frontmatter + 5-line "Look up a rating" section, `skills_link.SUGGESTED_CONFIG_LINE`, `cli.py` `--spec`/`--task-type` + `--project` help for `recommend` and `stats`, `README.md` line 50, and `skill-chanchi-audit-rounds/SKILL.md` frontmatter.
- `stats` and `recommend` without the new flags behave as before; prefix matching (`agent:model`), taxonomy validation, and executor-only role rejection work.
- `uv run pytest -q`: `1108 passed`; `chanchi privacy check`: `ok: true`, 0 leaks; no home path or real project name in `main...e79ae70`.

## Counts
- Blocking: 0
- Major: 1 (F1)
- Minor: 1 (F2)
- Total: 2
