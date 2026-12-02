# Private-Work Guard — Design

- **Status:** Draft (revised after the real-data gate, owner Revision 5, 2026-11-27)
- **Revision:** 5
- **Brief:** [private-work-guard.brief.md](private-work-guard.brief.md)
- **Revision note (2026-11-28):** The corpus has a second, read-only source: direct symlinks under the main worktree's `external-references/` directory. `corpus_empty` is emitted only when that source yields no item and the registered consumer rows are empty; a registered project is skipped as a reference target only when it has scanned items, including when the database file is missing.

## Context and threat model

chanchi is a **public** repository. Consumer projects hold private agents, skills, inventories and adoption
comparisons. Today `tests/test_privacy.py` blocks only (1) home paths and (2) reference-project names from
`external-references/`. Generic prose copied from a consumer item can land in a commit.

**Leak paths**

1. **Staged commits.** An agent stages a design, review or rule file that quotes a consumer item path, uses a
   stand-in name (`Project A`), or repeats a long phrase from a registered consumer item.
2. **Repository docs as the default.** Orchestrator skills still direct repository audits to
   `docs/designs/reviews/<topic>/`; consumer-derived work belongs in `SYNC/` and must not be committed here.
3. **Operational fingerprints.** `chanchi items scan` stores paths and hashes in `project_items`; nothing compares
   staged text against live item bytes at commit time.

**Goal.** Make leakage **impossible by default** (destination and conventions) and **caught at commit time**
(`chanchi privacy check` in hooks and `scripts/check`). Pointer text in `AGENTS.md`, `skill-chanchi-audit-rounds` and
`agent-chanchi-orchestrator` only directs agents to `SYNC/`; the check enforces the invariant.

**Privacy corpus.** Rules (a) `item_path` and (c) `fingerprint` use every **registered consumer** project: rows in
`project_items` whose `project_id` is not the chanchi source project. They also use each direct symlink in the main
worktree's `external-references/` folder whose resolved target is an existing directory, listed with `inventory.walk`
at check time (read-only, no registration, no database write, and no link following inside the target). A target
whose `main_worktree()` is this repository, or whose resolved path equals the path locator of a registered project that has scanned items, is skipped so
it is counted once. The chanchi main worktree is detected by comparing the project's path locator with
`projects.main_worktree()` (parent of the git common directory). A linked worktree of that repository counts as the
same project and stays out of the corpus; a check run there still reads `external-references/` on the main worktree.

Synthetic fixtures register only fake projects (`synthetic-consumer-*` slugs); no real consumer name, path or item
text appears in the repository.

## Limits

- **No database or empty consumer corpus.** Rules (a) and (c) are skipped with a `corpus_empty` warning only when
  both sources are empty: the database file is missing or has no consumer rows, and `external-references/` contributes
  no item (every target is skipped or `inventory.walk` finds none). A symlinked reference is still indexed when the database file is absent. A CI checkout without
  an operational database and without those symlinks therefore runs no rule that needs a consumer corpus
  (`item_path`, `fingerprint`). In `--tracked` mode `stand_in_name` does not scan prose. The practical enforcing
  points are the local `.githooks/pre-commit` hook (staged scan with a normal `CHANCHI_DB`) and `scripts/check` on a
  developer tree that has scanned consumers or reference symlinks — not the GitHub Actions job alone.
- **Commit messages and branch names** are not scanned (no `commit-msg` hook).
- **Already-committed stand-in placeholders** in historical docs are not rewritten; `--tracked` does not report them.
  New uses on added lines are still caught in `--staged`.
- **Hash subjects and mid-round edits.** The audited document is fixed at `audit open --sha256` and re-hashed on each
  `audit round --sha256`, not at `vote` or `close`. Editing the document bytes after the round opened requires a new
  `audit round --sha256` with the new hash.
- **Fast-forward merges and hooks off** remain gate warnings (`scripts/check`); misconfiguration does not weaken the
  design, but may skip checks locally.

## Adopt / Adapt / Avoid (external sources)

No external repository or paper is adopted wholesale. The approach adapts patterns already in chanchi:

- **Adapt:** `inventory.walk`, stored `project_items`, and git object reads; `items.check`-style problem lists;
  `tests/test_privacy.py` as a second line; JSON via `ChanchiError`.
- **Adapt:** Word n-gram (shingle) matching; `N = 8` and threshold 1 fixed in the design; detection proven by synthetic
  tests (below).
- **Avoid:** ML or embedding-based similarity — the brief fixes a pattern list for stand-ins and shingles for content.

## Part 1 — `chanchi privacy check`

### Command

```
chanchi privacy check [--staged | --tracked] [--path PATH ...] [--text LABEL] [--counts-only]
```

JSON output only (default `--format json` from the shared parser). Exactly **one** input mode per invocation
(mutually exclusive among `--staged`, `--tracked`, `--path`, `--text`):

| Mode | Behaviour |
|---|---|
| `--staged` | Default when no other mode is set. Scan the index: staged post-image text plus `git diff --cached --name-status` paths and staged symlink targets. |
| `--tracked` | Every path in `git ls-tree -r HEAD` (skip gitlinks). For each UTF-8 file, load `git show HEAD:path` and run `item_path` on the full text. Run `fingerprint` on prose files only (allowlist still applies). `stand_in_name` is not run. |
| `--path PATH` | Repeatable file paths under the **git top-level of the tree under test** (including a temp repo in tests). |
| `--text LABEL` | Read all of stdin as one blob; `LABEL` names findings (e.g. `(stdin)`). |

| Flag | Behaviour |
|---|---|
| `--counts-only` | Per-rule `counts` and `scan_warnings` only — no `findings`, no matched text, no paths outside the repository under test. Exit 2 on any finding; exit 1 on internal errors. |
| *(implicit)* | Full run on failure: `findings` plus `counts` and `scan_warnings` under `error.details`. |

**Git top-level.** `git rev-parse --show-toplevel` for the current working tree. Worktrees and test repos are valid;
no equality rule with the chanchi package checkout.

**SYNC paths.** The CLI refuses any `--path` under `sync.sync_dir()` before calling `privacy.py` (`cli.py` already
imports `sync`).

**Database and corpus (read-only).** The check never calls `inventory.scan`, never writes `CHANCHI_DB`, and never calls
`open_operational()` (which bootstraps). It opens `db.operational_path()` **read-only** when that file exists (same
existence guard as `_project_names` in `cli.py:530-531`, URI `?mode=ro` as in `db._read_version`). `CHANCHI_DB` still
selects the path via `operational_path()`. Load `project_items` rows for consumer projects, and merge items walked from
direct `external-references/` symlinks on the main worktree. If both sources are empty: rules (a) and (c) are
**skipped** with `corpus_empty` in `scan_warnings`; rule (b) still runs. On `database_busy`, fail closed with the
existing code.

**Fingerprint refresh.** Operators run `chanchi items scan` outside the check. Stale rows are a documented limit.

### Rules

| Code | What it detects | Fix hint |
|---|---|---|
| `item_path` | A normalized path token equal to a consumer `project_items.path`, the stored directory with a trailing `/SKILL.md` or `/AGENT.md`, or a prefix `stored_path/…` | `move the content to SYNC/` |
| `stand_in_name` | A stand-in placeholder (case-insensitive, word boundaries) on an **added** line in staged mode, or on paths from added/renamed entries and symlink targets (see below) | `move the content to SYNC/` |
| `fingerprint` | A word shingle of length `N` from scanned text that appears in the in-memory consumer index | `move the content to SYNC/` |

**Stand-in patterns** (closed list):

- `Project A`, `Project B`, `Project C`
- `Proyecto A`, `Proyecto B`, `Proyecto C`
- `project-a`, `project-b`, `project-c`, `project_a`, `project_b`, `project_c`
- `consumer project a`, `consumer project b`
- `proyecto consumidor a`, `proyecto consumidor b`, `proyecto consumidor c`

**`stand_in_name` scope.** In `--staged` mode: run on (1) paths from `git diff --cached --name-status` for added,
renamed, or symlink entries and on symlink targets git reports; (2) staged post-image text, but report a match only on
a line that is **newly added** in `git diff --cached -U0` (same intersection rule as `fingerprint`). In `--tracked`
mode: do not scan prose for stand-ins (grandfather committed historical docs). In `--path` and `--text` modes: scan all
lines. Exempt only `src/chanchi/privacy.py`,
its tests, and this design (patterns listed above). During implementation **rename** placeholder slugs in
`FEATURE_MAP.md`, `tests/test_adoption.py`, `tests/test_inventory.py`, `tests/test_items_global.py`, and
`tests/test_propose.py` to neutral names — no "list these lines" exemption branch.

**Path matching.** Split paths on `/`; reject `.`, `..`, and empty segments. A token matches if it equals the stored
item directory, equals `stored_dir/SKILL.md` or `stored_dir/AGENT.md` for directory items, or starts with
`stored_path/`. Apply the one-segment guard from `DEFAULT_ROOTS` plus that project's `project_item_dirs` rows.

**Text scope for `fingerprint` and `item_path`.** Skip `D` deletions, gitlink mode `160000`, and non-UTF-8 blobs.
`item_path` runs on every remaining file. `fingerprint` runs only on prose files (see Fingerprints). In
`--staged` mode: load `git show :path`, normalize, shingle, map spans to lines, and report `fingerprint` only when a
span intersects an added line (`git diff --cached -U0`); `line` is the first intersecting added line. In `--tracked` and
`--path` modes: load full file text (`HEAD` blob or path bytes), run `item_path` on the whole text and `fingerprint`
on prose, and report every hit; `line` is the first line of the span. Pure renames of text already committed are
covered by `--tracked`.

### Fingerprints (rule `fingerprint`)

**Scope.** Both the consumer corpus and candidate repository files are limited to prose by extension: `.md`, `.mdc`,
`.mdx`, `.txt` (case-insensitive). Code, scripts, and extensionless files are not fingerprinted. `item_path` and
`stand_in_name` still scan every UTF-8 file. `--text` is operator-supplied text, not a repository file, and is
fingerprinted.

**One normalization function** for corpus bytes, candidate text, and allowlist blobs:

1. Drop YAML frontmatter blocks and Markdown fence marker lines (keep fenced body and inline code).
2. Strip ATX heading marker characters (`#`), lowercase, collapse whitespace, map non-letter characters to spaces
   (Unicode letters kept).
3. Drop tokens of one character before shingling.

**Shingles:** contiguous sequences of `N` whitespace-separated words after normalization. **Threshold:** one matching
shingle reports a finding.

**`N`:** fixed at **8** (eight words per shingle). No search for a smaller or larger `N`; the Decisions row records this
owner choice after audit 21.

**Allowlist (from `HEAD`, never the working tree).** Build shingles of length `N` from every UTF-8 text file under
`skills/`, `agents/` and `src/` at **`HEAD`**, plus `README.md` and `FEATURE_MAP.md` at **`HEAD`**
(`git ls-tree -r HEAD -- skills agents src README.md FEATURE_MAP.md` + `git show HEAD:<path>`). Consumer
shingles present in the allowlist are dropped from the index.

**Index build at check time (no new table).** For each consumer `project_items` row, read UTF-8 prose files from that
project's registered root **at check time**, in memory, without following symlinks. **Directory items:** every UTF-8
prose file under the stored directory (including `references/`). **Single-file agents:** the file itself when it is
prose. If the root path is missing, emit `project_missing` in `scan_warnings` and skip that project's shingles.
Collect shingles minus allowlist into a set. `project_items` stores paths and content hashes only
(`migrations/006_items.sql`); shingles are not persisted.

**Findings.** Never echo matched private text. Each finding carries `file`, `line`, `rule`, `fix`, `detail`, and
`match_sha256` **only when** `rule` is `fingerprint` (short hex of the normalized shingle). Fixed `detail` strings per
rule (e.g. fingerprint: `"sequence matches a consumer item"`; others name the rule without private content).

### JSON shapes

Register `privacy_leak` in `ERROR_CODES`. Register the command with `leaf(..., project=False)` so `--project` is not
offered (`cli.py:657-659`).

**One payload shape:** `counts` and `scan_warnings` appear on every `--counts-only` result and on any run that
emitted a warning, even when exit 0. `findings` appear only on failure.

Clean success (no warnings, not `--counts-only`): `{ "ok": true }`.

Clean success with warnings or `--counts-only` success: `{ "ok": true, "counts": {...}, "scan_warnings": [...] }`.

Failure: raise `ChanchiError` with code `privacy_leak`; exit **2**. Payload via `to_dict()` — `error.details` holds
`findings` (each with `file`, `line`, `rule`, `detail`, `fix`, and `match_sha256` only for `fingerprint`),
`counts`, and `scan_warnings`; `message` count matches `len(findings)` and the sum of `counts`.

`message` count, `len(findings)`, and the sum of `counts` must match. `--counts-only` failure uses the same code with
`details` containing only `counts` and `scan_warnings`. `scan_warnings` entries: `{ "code": "...", "reason": "..." }` —
never an absolute filesystem path or consumer item path.

`ChanchiError` is emitted on **stderr** (`cli.py:997-999`); tests assert both streams on `--counts-only`.

### Module layout and hooks

- `src/chanchi/privacy.py`: normalization, allowlist from `HEAD`, in-memory fingerprint index, diff/post-image
  parsing, rule runners. Imports `inventory`, `projects`, `db`, `errors`; not `cli` or `sync`.
- `cli.py`: group `privacy`, leaf `check` with `project=False`; refuse `SYNC/` paths here.
- **`scripts/check`:** **before** `unset $(git rev-parse --local-env-vars)`, run
  `uv run chanchi privacy check` with `--staged` when the index is dirty (`git diff --cached --quiet` fails) and
  `--tracked` when the index is clean; then ruff and pytest as today.
- **`.githooks/pre-commit` (new):** `exec uv run chanchi privacy check --staged` only (index env intact; JSON default;
  no pytest). `git commit -a` and `git commit <path>` both execute this same hook line.
- **`.githooks/pre-push`:** unchanged — full `scripts/check`.
- **`pre-merge-commit`:** unchanged — `exec scripts/check` (`.githooks/pre-merge-commit:3`), which runs the dirty/clean
  privacy mode before env unset.

Agents must not bypass hooks with `git commit --no-verify`; session S4 adds that sentence to `AGENTS.md` § Items and
Other Projects (also stated in `agents/agent-chanchi-orchestrator/AGENT.md` and `docs/designs/chanchi-agents-mvp.md`).

**Pre-merge orchestrator probe:** `chanchi privacy check --tracked --counts-only` on the operational database (no
matched text). Any hit blocks merge until resolved. False positives on real consumer overlap are expected at `N = 8`;
this probe is the acceptance gate for committed tree text, not a substitute for the synthetic detection tests. A hit is
resolved before merge by rewording the committed text or by an allowlist change.

### Real-data gate (Revision 5)

The probe above, run on the tree before this revision, reported 206 hits. Counts by rule and file class:

| rule | license | code | prose |
|---|---:|---:|---:|
| `fingerprint` | 156 | 11 | 6 |
| `item_path` | 0 | 26 | 7 |
| `stand_in_name` | 0 | 0 | 0 |

## Part 2 — `chanchi audit open --sha256`

Audits of documents that live only in `SYNC/` must not require a repository commit.

```
chanchi audit open ... (--commit COMMIT | --version VERSION | --sha256 SHA256)
```

| Flag | Behaviour |
|---|---|
| `--sha256 HEX` | Subject bytes in `SYNC/`; `HEX` must match `^[0-9a-f]{64}$`. |
| `--commit` / `--version` | Unchanged for repository and global-item subjects. |

**Path checks.** Resolve `sync_root = sync.sync_dir()`; missing `SYNC` → `missing_prerequisite` (`field: sync`, hint
`chanchi sync init`). **`--ref`** is a relative path to a regular file under the sync root (inventories, designs,
`ITEMS/**`, `reviews/**`, and other `SYNC/` subtrees). Reject absolute `--ref`, `..` segments, symlinks inside `SYNC`,
and hash mismatch (`invalid_value`, `field: sha256`). Let `candidate = (sync_root / ref).resolve()` and
`root = sync_root.resolve()`. Accept only when `candidate` is a file and `candidate.relative_to(root)` succeeds (no
symlink escape outside the sync root).

**Refusals.** `--sha256` with `--commit` or `--version` on the same invocation → `invalid_value`. `--sha256` with
`--kind item` or `--kind adoption` → `invalid_value`. `--sha256` on a round whose round-1 `subject_at` is already
commit- or version-based → `invalid_value`.

**`subject_at`.** Store `sha256:<hex>` in `audit_rounds.subject_at`.

**`audit round`.** On a hash audit, accept **only** `--sha256` for rounds 2–3. On commit- or version-based audits,
refuse `--sha256`.

**Reports and launch.** `vote` and `close_round` stay **unchanged** — no re-hash (`audits.py:495-531`, `611-639`).
Scratch reports until close, then `SYNC/reviews/<topic>/` (`skill-chanchi-audit-rounds`). `<topic>` from
`reviews/<topic>/...` in `--ref`, else the filename stem (strip `.brief` before `.md`). Hash subjects: document identity
in launch **`prompt`**; `add_dirs` holds the seat report dir and sync root (`harnesses.py:83-92`; same for
**`audit unavailable`** refills in S3). **`audit open`** JSON includes `report_dir` (`SYNC/reviews/<topic>/`).

Repository audit reports: `docs/designs/reviews/<topic>/`.

## Part 3 — Default destination (session S4+)

One short paragraph in `AGENTS.md` § Items and Other Projects (≤150 lines, `tests/test_rules_budget.py`): consumer work
in `SYNC/`; `chanchi privacy check` on commits; no `--no-verify`. Same theme in `skill-chanchi-audit-rounds` (hash
subjects, scratch reports until close, then `SYNC/reviews/<topic>/`) and `agent-chanchi-orchestrator` (briefs name
`SYNC/`).

## Part 4 — `tests/test_privacy.py`

Keep home-path and reference-name tests. Add:

| Test | Reason |
|---|---|
| Untracked `docs/**/reviews/**` with a **stand-in** pattern only | Untracked files are not in the index; rule (b) patterns still must not appear in the tree. Real consumer paths and fingerprint hits are enforced when the file is staged. |
| Assert `.githooks/pre-commit` invokes `privacy check --staged` | Wiring guard. |

Staged diff, fingerprints, and JSON shapes belong in `tests/test_privacy_check.py`. `--text` mode is ad hoc and outside
the exit signal.

## Part 5 — Tests (synthetic projects only)

New `tests/test_privacy_check.py`:

1. **`privacy check --staged`** rejects a staged path quoting a scanned consumer item → `item_path`.
2. **`--staged`** rejects a staged private paragraph from the fixture → `fingerprint`.
3. **`--staged`** accepts generic chanchi boilerplate with no consumer overlap → exit 0.
4. **`--staged`** rejects `Project B` on an added line → `stand_in_name`.
5. **`--counts-only`** failure: exit 2, `counts` only in `details`, no private text in stdout **or stderr**.
6. **`test_audit_open_sha256_round_trip`:** scratch `CHANCHI_DB` + `CHANCHI_SYNC`; subject under `ITEMS/` (not only
   `reviews/`); open with matching hash; assert JSON `report_dir` is `SYNC/reviews/<topic>/`; `audit vote` and
   `audit close`; `audit round --sha256` for round 2; assert `subject_at` is `sha256:<hex>`; wrong hash, path outside
   `SYNC`, mixed flags refused.
7. **Allowlist from `HEAD`:** stage a consumer phrase into `skills/**/SKILL.md` without committing — still `fingerprint`.
8. **Unregistered checkout and linked worktree** excluded from corpus.

9. **`test_privacy_check_pre_commit_hook`:** temp repo with `core.hooksPath` pointing at the real `.githooks/`; staging a
   stand-in makes both `git commit <path>` and `git commit -a` fail, and the test asserts the failure is `privacy_leak`
   (exit 2 with that code in the JSON), not a `uv` or environment error.

All slugs and bodies use `tmp_path` git repos only.

## Fingerprint detection (synthetic)

**Deliverable:** staged-scenario tests in `tests/test_privacy_check.py` at **`N = 8`**, threshold **one shingle**.

| Case | Expect |
|---|---|
| Staged file quoting a scanned synthetic consumer item | Reject (`item_path` and/or `fingerprint`) |
| Staged generic chanchi prose with no consumer overlap | Accept (exit 0) |
| Staged text copying chanchi boilerplate from `skills/`, `agents/` and `src/` at **`HEAD`** only | Accept — allowlist suppresses shared shingles |
| Consumer license and code text also present in the candidate | Accept — those files are not fingerprinted; prose still rejects |
| Single-character tokens | Dropped before shingling; they neither form a shingle nor change one |
| Staged text copying `README.md` or `FEATURE_MAP.md` at **`HEAD`** | Accept — allowlist suppresses those shingles |

There is **no** tree-wide search for `N` and no fixture that copies committed public prose into the consumer corpus to
force a pass. Committed-tree false positives at `N = 8` are accepted; the orchestrator runs
`chanchi privacy check --tracked --counts-only` on the operational database before merge and blocks on any hit.

## Rejected alternatives

| Alternative | Reason |
|---|---|
| Allowlist from working tree | Staged edits could launder shingles (R1 C1). |
| `inventory.scan` inside the check | Writes DB and hides missing corpus (R1 C6). |
| Full `scripts/check` on `pre-commit` | Unsets index env and runs full pytest (R1 C2, C18). |
| `--range` for CI / pre-push | Shallow fetch and missing `@{u}` break range scans; full `--tracked` covers the same commits (R2 C7). |
| `stand_in_name` on all `--tracked` text | Fails on grandfathered historical docs (R2 C1). |
| Persisted shingle table | Needs migration; check-time read is enough (R2 C5). |
| Custom text output format | Conflicts with `render_text`; JSON names file, rule, fix (R2 C9). |
| Semantic similarity | Non-deterministic; brief mandates shingles and fixed stand-ins. |

## Test plan (exit signal mapping)

| Exit signal | Test / gate |
|---|---|
| `scripts/check` green | Privacy check before env unset (`--staged` or `--tracked`); hooks as above |
| Synthetic reject (staged) | `test_privacy_check_rejects_item_path`, fingerprint, stand-in |
| Accept boilerplate | `test_privacy_check_accepts_boilerplate` |
| Audit hash E2E | `test_audit_open_sha256_round_trip` through vote, close, round |
| Synthetic fingerprint detect | Staged reject/accept cases at `N = 8` in Part 5 |
| Pre-merge tree gate | Orchestrator `--tracked --counts-only` on operational DB (any hit blocks) |
| Pre-commit hook forms | `test_privacy_check_pre_commit_hook` (`git commit <path>` and `git commit -a`) |

## Decisions

| Decision | Status | Note |
|---|---|---|
| Shingles after one shared normalization | Confirmed | Corpus, candidate, allowlist |
| `N = 8` and threshold 1 | Changed | Owner Revision 4: fixed `N`, no `git ls-files` search; synthetic staged tests prove detection |
| Allowlist from `HEAD` `skills/` + `agents/` + `src/` + `README.md` + `FEATURE_MAP.md` | Changed | Revision 4 limited the allowlist to `skills/` + `agents/` at `HEAD`. Revision 5 adds `README.md`, `FEATURE_MAP.md` and `src/` at `HEAD` (chanchi's public code; consumer items quote it) |
| Prose-only fingerprints | Changed | Revision 5: corpus and candidate files limited to `.md`, `.mdc`, `.mdx`, `.txt`. `item_path` and `stand_in_name` still scan every file |
| Drop one-character tokens | Changed | Revision 5: after normalization, before shingling |
| Consumer-only corpus | Changed | Brief scan targets registered projects; design excludes chanchi via `main_worktree()` so public agent paths are not corpus fodder |
| Check-time file read for fingerprints | Confirmed | No migration |
| `ChanchiError` + `privacy_leak` | Confirmed | Findings under `error.details` |
| No private text in output | Confirmed | `match_sha256` on fingerprint only |
| `vote` / `close` unchanged for hash subjects | Confirmed | Reports land in `SYNC/reviews/` after close |

Open questions: none.

## Implementation map

| Session | Deliverables |
|---|---|
| S2 | `privacy.py`, CLI (`project=False`), `privacy_leak`, `FEATURE_MAP.md` entry, `scripts/check`, `.githooks/pre-commit`, `tests/test_privacy_check.py` incl. synthetic staged tests and pre-commit hook test; rename fixture slugs in map + four test modules |
| S3 | `audit open --sha256`, `audit round`, `report_dir`, launch `prompt` + `add_dirs` (incl. `audit unavailable`), audit tests |
| S4 | Pointer edits (`AGENTS.md` ≤150 lines, skills, orchestrator), `test_privacy.py` untracked stand-in scan |

## Resolution (audit 21)

**Round 1 (C1–C23)**

| C-id | Section | One-line fix |
|---|---|---|
| C1 | Fingerprints § Allowlist | Allowlist from `HEAD` blobs, not worktree |
| C2 | Module layout § hooks | `pre-commit` runs `--staged` with index intact; check before env unset in `scripts/check` |
| C3 | Rules § exemptions | Stand-in on added lines; rename fixtures; exempt pattern sources only |
| C4 | Command, hooks, Decisions | `--tracked` on CI; dirty index → `--staged`; `--no-verify` in `AGENTS.md` |
| C5 | JSON shapes | `privacy_leak` + `error.details`; counts-only failure specified |
| C6 | Database and corpus | Read-only open; no `scan`; `corpus_empty` warning |
| C7 | Fingerprint measurement | Required pytest on `git ls-files` @ `HEAD`; non-vacuous fixture |
| C8 | Diff and rename scope | `name-status` paths + symlink targets |
| C9 | Diff and rename scope | Staged post-image via `git show :path`; fence markers only |
| C10 | Fingerprint index build | All UTF-8 text under directory items |
| C11 | Part 5, Test plan | `--staged` tests; hash audit through vote/close/round |
| C12 | Implementation map | `FEATURE_MAP.md` in S2 |
| C13 | Command § modes | Mutual exclusion; drop checkout-equality rule |
| C14 | Part 2 | Full `sha256` refusals, `SYNC` resolve, report paths |
| C15 | Findings, JSON | No echoed shingles; outside-path ban all modes |
| C16 | Scan limits | Commit messages / branches out of scope |
| C17 | Part 4 | Untracked: stand-ins only |
| C18 | Module layout § hooks | `pre-commit` without pytest |
| C19 | Context, Part 5 | `main_worktree()` detection; worktree test |
| C20 | Stand-in patterns | Closed Spanish list |
| C21 | (fixtures) | Placeholders only — no concrete consumer slug in docs |
| C22 | JSON, Part 3 | `errors` import; one normalization; `AGENTS.md` budget |
| C23 | Path matching | `DEFAULT_ROOTS` + `item_dirs`; `SKILL.md`/`AGENT.md` suffix |

**Round 2 (C1–C12)**

| C-id | Section | One-line fix |
|---|---|---|
| C1 | Rules § `stand_in_name` | Added lines and added/renamed paths only; grandfather history; rename map + four tests |
| C2 | Database | `operational_path()` read-only when file exists; no bootstrap |
| C3 | Measurement | Non-vacuous fixture; `N` chosen by test; 6 directory items under `DEFAULT_ROOTS` |
| C4 | Fingerprints | Single normalization pipeline |
| C5 | Index | Check-time read; no shingle table; `project_missing` |
| C6 | Part 2 | `vote`/`close` unchanged; reports after close; launch `prompt` + `add_dirs`; `report_dir` |
| C7 | Hooks | Drop `--range`; dirty → `--staged`, clean → `--tracked` |
| C8 | JSON | One payload shape; `project=False`; per-rule `detail` |
| C9 | Output | JSON only; drop custom text line |
| C10 | Module layout | `SYNC/` refuse in CLI; one `AGENTS.md` paragraph |
| C11 | Limits | Stdout+stderr asserts; skip `D`/gitlink/non-UTF-8; prefix wording |
| C12 | Hooks / tests | Hook line covers both commit forms; `--text` outside exit signal |

**Round 3 (owner Revision 4)**

| C-id | Section | One-line fix |
|---|---|---|
| C1 | Fingerprints, Fingerprint detection | Fixed `N = 8`; synthetic staged tests; drop circular tree measurement; pre-merge `--tracked --counts-only` gate |
| C2 | Limits, Command, Rules | `--tracked` full text for `item_path`/`fingerprint`; CI without corpus; enforce via hook + `scripts/check` |
| C3 | Part 2 | Any regular file under `SYNC/`; containment via `relative_to(sync_root)`; `mark_unavailable` launch; `report_dir` in test |
| C4 | Limits, Part 2, Part 4–5, Decisions | Re-hash at `open`/`audit round --sha256`; hook commit-form test; **Changed** decision rows |