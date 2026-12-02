# Brief: follow the updated Cursor CLI

Change: `cursor-cli-update` (adhoc). Branch `fix/cursor-cli-update`, worktree
`.claude/worktrees/cursor-cli-update`. Risk tier: **medium** (changed launch behavior; one auditor).

## Why

The Cursor CLI (`agent`) changed. Verified on 2026-12-02 with `agent --help`, `agent --list-models`
and real headless runs:

- `--trust` and `--force` no longer exist. Unattended runs use `--permission-mode bypassPermissions`
  (values: `default`, `acceptEdits`, `auto`, `dontAsk`, `bypassPermissions`, `plan`).
- Model ids no longer carry the effort or a `cursor-` prefix (`grok-4.7`, `composer-2.5`). Effort is
  `--reasoning-effort <effort>` (alias `--effort`).
- `--add-dir` is refused at session start: `Couldn't create session: Invalid params:
  "additionalDirectories is not supported: a session works only in its cwd"`. A Cursor run can read
  and write only inside its working directory.
- A headless run that worked today: `agent -p --permission-mode bypassPermissions --model grok-4.7
  --reasoning-effort medium --output-format json -- "<prompt>"`, run from the worktree, with the
  report written to a git-ignored folder inside it.

`chanchi audit open` therefore prints a Cursor launch line that fails.

## Do

1. `src/chanchi/harnesses.py` `launch`, `cursor` branch: emit
   `agent -p --permission-mode bypassPermissions --model <m>[ --reasoning-effort <e>] -- "<role prompt>" < /dev/null`.
   Add `--reasoning-effort` only when `effort` is given. Ignore `add_dirs` for `cursor`, as `opencode`
   already does, and update the docstring. Keep the role-prompt text.
2. Tests: `tests/test_harnesses.py` and `tests/test_audits.py` expectations for the new line,
   including with and without effort and with `add_dirs` given (no `--add-dir` emitted).
3. A seat that cannot write outside its working directory needs its private report inside the
   workspace. In `skills/skill-chanchi-audit-rounds/SKILL.md` step 3, add one sentence: for a
   harness whose line has no `<report-dir>` (opencode, Cursor), give a report path the harness can
   write; for Cursor that is a folder inside the worktree ignored through `.git/info/exclude`, never
   `.gitignore`. Keep the skill under its line budget.
4. Docs: `AGENTS.md` Working Conventions (lines ~129 and ~135): Cursor uses
   `--permission-mode bypassPermissions`; the owner authorized it on 2026-12-02 as the replacement
   for `--trust --force` (2026-11-23). Keep `AGENTS.md` at 150 lines or fewer. `README.md` line ~77:
   new example line. `skills/skill-chanchi-verify/SKILL.md` line ~32: drop `--trust` from the
   example. Do not edit `docs/designs/cursor-harness*.md` or anything under `docs/designs/reviews/`:
   they record the past.

Check `agent --help` yourself before relying on any flag above.

## Out of scope

The model catalog and rating history (old ids such as `grok-4.7-medium`) are handled by a later
change. Do not touch `src/chanchi/catalog.py`, migrations or the database.

## Rules

- Never read the real `SYNC/`, the operational database or `external-references/`. Use the scratch
  `CHANCHI_DB` and `CHANCHI_SYNC` you were given for every command.
- While working run only `uv run pytest -q tests/test_harnesses.py tests/test_audits.py
  tests/test_rules_budget.py tests/test_agent_rules.py`. Run `scripts/check` once at the end.
- Do not commit. Write the report to the path in the launch prompt: files changed, real command
  output, and any choice the brief left open.
