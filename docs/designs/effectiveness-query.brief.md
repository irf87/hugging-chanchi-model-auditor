# S1 — let any agent answer "how effective is model X for task type Y?"

Role: agent-chanchi-executor. Risk tier: medium. Worktree: the one you run from (branch
`feat/effectiveness-query`). `CHANCHI_DB` and `CHANCHI_SYNC` are exported to scratch paths. Never
read the operational database, any `SYNC/` folder or `external-references/`. Do not commit.
Touch only the files named below. While working run only `uv run pytest -q tests/test_cli.py
tests/test_scoring.py tests/test_skills_link.py` (whichever exist); run `scripts/check` once at the end.

Owner decision (2026-11-28): ratings are shared across every project; a project filter is optional.

## Edits

1. `skills/skill-chanchi-model-selection/SKILL.md`: the frontmatter `description` adds a "Use when"
   clause for questions such as "how effective is model X for task type Y" or "which model does
   best at Y", outside planning. Add a short section "Look up a rating" (≤ 8 lines): no change is
   opened; use `chanchi stats --by task-type --spec <agent:model[:effort]> --task-type <type>`, or
   `chanchi recommend` with one spec in `--available`; ratings come from every project.
2. `src/chanchi/skills_link.py` `SUGGESTED_CONFIG_LINE` (~lines 16-19): add "or to answer how
   effective a model is for a task type" to the model-selection clause. Update any test that
   pins that string.
3. `src/chanchi/cli.py` `stats` parser (~line 843) and `src/chanchi/scoring.py` `_executor_stats`
   (~line 184): optional `--spec agent:model[:effort]` (prefix match on agent:model when no effort)
   and `--task-type <code>` (validated against the taxonomy) filters for `--role executor`. Add tests.
4. `recommend` never filters by project: give its parser its own `--project` help (or none) stating
   that ratings come from every project; in `stats`, the `--project` help says that omitting it
   covers every project. Behavior of `recommend` and `stats` without the new flags is unchanged.
5. `README.md` line ~50: model-selection is used while planning and to look up a model's rating.
6. `skills/skill-chanchi-audit-rounds/SKILL.md` frontmatter `description`: replace "one auditor
   by default, two for a critical subject, three only when the human asks" with "one auditor for a
   medium change, two for a critical one, three only when the human asks; low changes are not
   audited".

## Report

`<scratch>/S1-report.md` path given in the prompt. First line `STATUS: COMPLETE | STOPPED | BLOCKED`,
then files changed, one example `stats --spec ... --task-type ...` output on synthetic data, and
the `scripts/check` last line. Under 40 lines.
