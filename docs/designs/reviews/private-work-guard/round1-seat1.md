VERDICT: FAIL

Audit 21, seat 1. Subject: `docs/designs/private-work-guard.md` at `972fbb6`. Request: `private-work-guard.brief.md`.
Checked against `src/chanchi/` (inventory, audits, errors, cli, taxonomy, sync, projects), `scripts/check`, `.githooks/`,
`tests/test_privacy.py`, `FEATURE_MAP.md`. I ran no command against the operational database and did not read `SYNC/`.

## Findings

**F1 — blocking — Fingerprint allowlist is built from the working tree, so it can launder the very edit being checked**
- Where: § Fingerprints, step 5 ("chanchi's own item trees at `skills/` and `agents/` in this repository, via `inventory.walk`").
- Problem: `inventory.walk(root, ["skills","agents"])` reads the files on disk. The brief's Part 3 requires pointer edits to
  `skills/skill-chanchi-audit-rounds/SKILL.md` and `agents/agent-chanchi-orchestrator/AGENT.md`. If an agent stages private-derived
  text into one of those files, that text is in the working tree, so its shingles join the allowlist and are dropped from the
  consumer index. The check passes the leak.
- Evidence: design text says the allowlist is "all shingles of length N from chanchi's own item trees ... in this repository"; no
  `HEAD`/committed-blob source is stated. `walk` reads `folder/main_name` from disk (`inventory.py` `_Walk.item`).
- Fix: build the allowlist from `git show HEAD:<path>` (the committed tree, a read of blobs with `git ls-tree`), never the
  working tree or index. Add a test: a consumer phrase staged into `skills/**/SKILL.md` must still be a `fingerprint` finding.

**F2 — blocking — `scripts/check` unsets `GIT_INDEX_FILE`, so the staged-diff check sees nothing for `git commit -a` or `git commit <path>`**
- Where: § Module layout (`.githooks/pre-commit` execs `scripts/check`, which runs `privacy check --staged`).
- Problem: `scripts/check` line 7 runs `unset $(git rev-parse --local-env-vars)`, which clears `GIT_INDEX_FILE`. Git points the hook
  at a temporary index for `commit -a` and for `commit <paths>`. After the unset, `git diff --cached` reads the real index, which
  does not yet hold the content being committed.
- Evidence (reproduced in a scratch repo with a hook that unsets the variable then runs `git diff --cached --name-only`):
  `git commit -qm x a` printed `IDX=.../.git/next-index-NNN.lock` and an empty diff; `git commit -qam y` printed
  `IDX=.../.git/index.lock` and an empty diff. The check would run clean on a leak.
- Fix: the pre-commit wrapper must capture the staged diff (or `GIT_INDEX_FILE`) before `scripts/check` clears the environment, e.g.
  `privacy check` run directly from `.githooks/pre-commit` first, with `scripts/check` keeping its unset for pytest only. Test it with
  `commit -a` and `commit <path>`.

**F3 — major — The zero-false-positive measurement is not reproducible and does not discriminate**
- Where: § Fingerprint measurement table and "Decisions".
- Problems:
  1. The table reports 21 shingles at every `N` from 6 to 13. A fixed paragraph of L words yields `L-N+1` shingles, which changes
     with `N`; a constant 21 is not possible for one paragraph, so the numbers cannot have come from the stated procedure.
  2. The fixture copies `skills/skill-chanchi-verify/SKILL.md` and the allowlist is built from the same file, so every copied
     shingle is removed by construction. Only the unique private paragraph remains, and it trivially matches nothing in the tree.
     Zero false positives is guaranteed, and the result is identical for all `N`, so it does not support `N = 8` over any other value.
  3. The allowlist covers `skills/` and `agents/` only, but the scan covers every `git ls-files` file (README, `docs/designs`,
     `AGENTS.md`, tests, `FEATURE_MAP.md`). A real consumer item that reuses phrases from those files (consumer skills routinely quote
     rules or README text) matches committed text and is a false positive the measurement never tested.
  4. No script or command is given, so a reader cannot rerun it. The brief asks for a reproducible measurement.
- Fix: publish the measurement script (or a pytest, as the test plan already names `test_privacy_fingerprint_no_false_positives_on_tree`
  as "optional slow"; make it required). Use at least one synthetic item that quotes `AGENTS.md`, README and design phrases, and report
  per-`N` shingle counts that vary correctly. Either widen the allowlist to all committed text or show it is not needed.

**F4 — major — Stand-in rule collides with text already in the repository and with the design/tests themselves; no exemption**
- Where: § Rules (`stand_in_name`), Part 5.
- Problem: `FEATURE_MAP.md` already contains `project-a` / `project-b` slugs (lines 478-541 at `972fbb6`), and this design lists
  `Project A`, `project-a` etc. Part 5 test 4 stages `Project B`. Any staged edit touching those lines, the design, `privacy.py`
  (which holds the pattern list) or the tests fires `stand_in_name`, and `scripts/check` then blocks the very change that implements it.
  The design offers no exemption (path allowlist, inline marker, or test-fixture escape), and does not mention the existing hits.
- Evidence: `git grep -niE "project[ _-][abc]([^a-z]|$)" 972fbb6` lists `FEATURE_MAP.md:478,479,512,...`.
- Fix: state an exemption mechanism (for example, paths `privacy.py`, `tests/test_privacy*.py`, `docs/designs/private-work-guard*.md`
  excluded from rule (b) only, or a documented inline marker) and rename the `FEATURE_MAP.md` slugs. Say which.

**F5 — major — Coverage holds only on the commit path; push, CI, history, commit message and rename gaps are neither closed nor stated as limits**
- Where: Part 1 wiring, § Rejected alternatives, Decisions.
- Problems:
  1. `pre-push` and `pre-merge-commit` also run `scripts/check`, but `--staged` on push is an empty diff. Content committed with hooks off
     (`core.hooksPath` unset; `scripts/check` only warns) is never scanned at push. No `--range <rev>..<rev>` mode exists.
  2. CI has no consumer corpus (design admits "CI counts-only on empty corpus"), so CI enforces nothing for rules (a) and (c). Rule (b)
     could run in CI over added lines of the PR range; the design does not say so.
  3. Commit messages, branch names and file paths are not scanned (rules read added lines only). A private item path as a new file name
     or in a commit message passes. A rename shows no added lines with `-U0` unless `--no-renames` is used; the design does not set it.
  4. The Part 4 untracked-file test scans with "a static deny list ... from synthetic fixtures only in tests", so it cannot catch a real
     registered project's paths; it only checks stand-ins. That limit is not stated.
- Fix: add a `--range` mode wired into `pre-push` (and CI for rule b), use `--no-renames`, add a `commit-msg` hook or list it as a
  limit, and add a "Limits" section naming each remaining gap (hooks off, paraphrase, items shorter than 8 words, untracked files).

**F6 — major — Hunk-based normalization is undefined: `-U0` hunks lose the context that fence/frontmatter stripping needs**
- Where: § Fingerprints step 1 and § Diff scope.
- Problem: Normalization strips frontmatter, fenced blocks and headings, but the candidate text is "added lines" from `git diff -U0`.
  A hunk may start inside a fence or after the frontmatter opening line, so stripping is wrong or impossible. The design does not say
  whether shingles run per line, per hunk or per post-image file, nor how a finding maps to a line when shingles span lines. Stripping
  "fenced code blocks" also lets private code be pasted inside a fence and pass. Item bodies are normalized the same way, so a
  consumer item's fenced content is never fingerprinted.
- Fix: normalize the whole post-image file (`git show :path`), build shingles there, report findings only for shingles that overlap an
  added line, and keep fenced content (strip only the fence markers). Specify the line mapping.

**F7 — major — `privacy_leak` payload does not fit the existing error envelope**
- Where: § JSON shapes.
- Problem: `ChanchiError.to_dict()` (`errors.py` lines 63-73) emits only `code`, `message`, `field`, `valid_values`, `hint`, `details`.
  The design puts `findings` and `counts` at the top level beside `error`, and says "stdout/stderr follow the usual format flag",
  which is not how the CLI renders errors (check the `_run` path in `cli.py` around line 988). `privacy_leak` also has no precedent for
  carrying a list. Implementation would need either an `errors.py` change or `details={"findings": ..., "counts": ...}`.
  Also, the success payload `scan_warnings` and `clean` are new keys the design does not reconcile with other commands.
- Fix: put `findings`/`counts` under `error.details` (the existing slot) and show the exact envelope; state exit 2 for findings and 1 for
  internal errors per `EXIT_VALIDATION`/`EXIT_INTERNAL`. Define the text format as the `--format text` rendering of that same envelope.

**F8 — major — `--sha256` audit flow is incomplete and its subject is mutable**
- Where: Part 2.
- Problems:
  1. A hash is not an immutable snapshot like a commit: the file can change after open. Nothing re-hashes at `vote`, `close`, or
     `audit round`, so seats can vote on bytes that no longer match `subject_at`. `vote --report` is also unvalidated (`audits.py`
     line 515 is only `_text`), so the report location rule (`SYNC/reviews/<topic>/`) is documentation only.
  2. `sync.sync_dir()` returns `None` when SYNC is absent (`sync.py` line 52-55) and `open_audit` receives `sync_root=None`. The design
     does not say which error applies (`missing_prerequisite`, hint `chanchi sync init`, as `sync.require` does).
  3. `--ref` is "relative to SYNC/"; no rule for `..`, absolute paths or symlinks inside `SYNC/` (which is itself usually a symlink to a
     user folder) that resolve outside it. `Resolved file not under sync_dir()` needs `resolve()` semantics stated, plus symlink refusal
     consistent with `inventory.walk`.
  4. `_round_subject` and `_subject_at` currently demand exactly one of commit or version; `_subject_at` error text and field must be
     updated, and `audit round` (mutually exclusive group, `cli.py` line 912) needs the third flag. The design says "refuse mixing with
     `--commit` when the original subject was hash-based" but gives no rule for repository subjects switching to `--sha256`.
  5. Orchestrator launch lines (`REPORT_DIR`) and the auditors' read access to SYNC paths are not covered end to end (open, launch,
     vote, close is asserted, not shown). The "Default report directory" rule has a topic derivation ("first component after
     `reviews/`") that fails for `--ref reviews/x.md` (no subdirectory).
- Fix: re-hash on `vote` and `close` (refuse with `invalid_value`, field `sha256`) or document that the orchestrator must; define the
  SYNC-missing error; specify path resolution and symlink refusal; show one worked open/vote/close/round command sequence.

**F9 — minor — Corpus-exclusion decision: reasoning right, mechanism underspecified**
- Where: § Context ("Privacy corpus"), Decisions.
- Excluding the chanchi project is supported: its items are public, and flagging `.cursor/agents/agent-chanchi-*` would fire on
  generated wrappers. But the exclusion is "detected the same way as `projects.register`" without saying what happens when chanchi is
  not registered, when `project_root` is a worktree, or when a consumer's item path equals a chanchi path (for example both have
  `skills/<x>/SKILL.md`). Single-segment-under-root paths such as `.claude/skills/x` are common to many repos; the item-path rule will
  match public chanchi text that names generic paths. The allowlist decision (shingles from `skills/` and `agents/`) is supported by the
  design's claimed failed measurement, but that "failed measurement with `.agents/skills` only" is not reproduced anywhere in the
  document (see F3).
- Fix: state the exclusion key (project locator vs slug), test the unregistered and worktree cases, and mark the two executor changes
  to the brief as evidence-backed only after F3 is fixed.

**F10 — minor — Performance and side effects of the hook are not addressed**
- Where: § Module layout.
- `.githooks/pre-commit` runs all of `scripts/check`, which includes `ruff` and the full `pytest -q` (about 83 s in the design's own
  baseline) on every commit. The check also runs `inventory.scan` on every registered project on every commit, which writes
  `project_items` to the operational database, the opposite of the "`--counts-only`" read-only framing. Contention (`database_busy`)
  with other agents is not discussed.
- Fix: run only `privacy check --staged` (and maybe ruff) in `pre-commit`; keep the full gate on `pre-merge-commit`/`pre-push`. Add a
  `--no-scan` or read-only fingerprint path and state the DB-busy behaviour (fail closed or warn).

**F11 — minor — Test plan and exit-signal mapping**
- Where: Part 4, Part 5, § Test plan.
- The brief's exit signal maps well for the item-quote reject, boilerplate accept and audit-by-hash round trip. Gaps: no test for F1/F2
  gaps; tests 1-2 say "stage a file" but use `--path`, which is not the staged path; no test for `--text -`; test 7 (allowlist) tests
  an allowlist the design never defines at the commit level; zero-FP test is "optional slow". Part 4's "extend pytest where the CLI
  cannot run" is met only by the untracked test and a hook-wiring assert.
- Fix: make the tree-wide no-FP test required, add the F1/F2 regression tests, and use real `git add` plus the hook in a temp repo.

**F12 — minor — Item path rule precision**
- Where: § Path matching.
- "At least two path segments or one segment under a known root" still matches common names (`skills/foo`) and the allowed roots list is
  hardcoded while `project items-dirs` lets projects add roots. No normalization for `./`, backslashes, or trailing `SKILL.md` forms is
  given.
- Fix: derive roots from `inventory.DEFAULT_ROOTS` plus the per-project `item_dirs`, and specify matching on normalized segments.

## Checks that passed

- Item 5 (no real project, no private content, no home path): I found none in the design. The scratch-path line in "Verification
  commands" gives `/tmp/.../scratchpad/pwg/S1.db`, which is not a home path. `<chanchi-main-worktree>` is a placeholder.
- Part 3 (pointer text) is short and states the destination; it points to the check as the carrier, as the brief asks.
- Adopt/Adapt/Avoid section exists and states no external source is adopted.
- `--sha256` refusals (`--commit`/`--version`, `--kind item`, outside SYNC, hash mismatch) fit `invalid_value` and the existing
  `subject_at` column with no migration.

## Counts of open findings

- blocking: 2 (F1, F2)
- major: 6 (F3, F4, F5, F6, F7, F8)
- minor: 4 (F9, F10, F11, F12)
