# Brief: automatic privacy corpus and register path fix

Change: `privacy-corpus-auto` (adhoc). Branch `feat/privacy-corpus-auto`, worktree
`.claude/worktrees/privacy-corpus-auto`. Risk tier: **critical** (privacy guard; two auditors).

## Why

`chanchi privacy check` builds its consumer corpus (rules `item_path` and `fingerprint`) only from
`project_items` of registered projects (`src/chanchi/privacy.py` `_corpus`, `_load_corpus`). A
reference project that was never registered or scanned is silently unprotected. The repository
already keeps local symlinks to reference projects in an ignored `external-references/` folder at
the main worktree root (`AGENTS.md`, `tests/test_privacy.py` `REFS`). The check must also read the
targets of those symlinks automatically, with no registration and no write.

Separately, a project's stored path once pointed at a linked worktree that was later deleted, which
broke commands that resolve the project root. `projects.detect()` returns `--show-toplevel` (the
linked worktree) as the path, and `projects.ensure()` stores it in `projects.path` when a record is
first written from a linked worktree.

## Do

### 1. Corpus from `external-references/` (`src/chanchi/privacy.py`)

- Add a corpus source: for each direct entry of `main_worktree(top) / "external-references"` that is
  a symlink whose resolved target is an existing directory, treat the target as a consumer root.
  Use `projects.main_worktree(top)`, not `top`, so a check run in a linked worktree finds the folder.
- Skip a target whose `projects.main_worktree()` equals the chanchi main worktree, and skip a target
  already covered by a registered project's path locator (compare resolved paths), so nothing is
  counted twice.
- List its items with `inventory.walk(target, list(inventory.DEFAULT_ROOTS))` (read-only, never
  follows links). Feed each found item into the same `_Item` list and the same shingle set that
  registered items use (same `_read_item`, `_is_prose`, allowlist).
- This source must work when the operational database file is missing: `_corpus` currently returns
  `corpus_empty` early in that case. Merge both sources; emit `corpus_empty` only when both are
  empty.
- Never write the database, never call `inventory.scan`, never write inside a target, never follow a
  symlink inside a target. A dangling or non-directory symlink is ignored silently.
- No finding or warning may print a target path, a reference name or item text (keep the existing
  hashed `match_sha256` output).

### 2. Register path fix (`src/chanchi/projects.py`)

- `detect()` returns the main worktree path (`main_worktree(cwd)`) as the path, keeping today's slug
  logic. Check every caller of `detect()` and `identify()` (search the whole repository) and keep
  their behavior otherwise.
- Write a test that fails before the fix: a record written first from a linked worktree stores the
  main worktree path in `projects.path`.

### 3. Docs

- `docs/designs/private-work-guard.md`: update the "Privacy corpus" paragraph and the
  "No database or empty consumer corpus" limit to describe the second source in two or three
  sentences. Add a dated revision note.
- `README.md` / `FEATURE_MAP.md`: only if they describe the corpus sources; one line each.

## Tests (synthetic only)

In `tests/test_privacy_check.py` (and `tests/test_projects.py` for part 2), with a scratch
`CHANCHI_DB` and `tmp_path` repositories:

- A fake reference project under `tmp_path` with a `.agents/skills/skill-chanchi-synthetic-consumer-x/SKILL.md`,
  linked from `external-references/synthetic-consumer-x`: a staged file copying its prose is
  reported (`fingerprint`), and a staged file naming its item path is reported (`item_path`), with no
  database file present.
- The same from a linked worktree of the checked repository.
- A dangling symlink, a symlink to a file, and a symlink to the checked repository itself add
  nothing; a symlink inside the target is not followed.
- A target also registered in the database is counted once.
- The database file is unchanged after the check (compare bytes or mtime), and nothing is written
  under the target.

Use only `synthetic-consumer-*` names. No home path, no real project name in any committed file.

## Out of scope

Any other privacy rule, `stand_in_name`, the allowlist, `items scan`, CI.

## Rules

- Never read the real `external-references/`, the real `SYNC/` or the operational database. Set
  `CHANCHI_DB` and `CHANCHI_SYNC` to scratch paths for every command you run.
- While working run only the targeted tests (`uv run pytest -q tests/test_privacy_check.py
  tests/test_projects.py`). Run the full gate (`scripts/check`) once at the end.
- Do not commit. Write your report to the path given in the launch prompt: files changed,
  verification commands with their real output, and any choice the brief left open.
