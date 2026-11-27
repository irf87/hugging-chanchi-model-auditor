VERDICT: FAIL

Audit 21 round 2, seat 1. Subject: `docs/designs/private-work-guard.md` at `b29c6be` (Revision 2), read with `git show`. I used no operational database and did not read `SYNC/`. I read only my own round-1 report.

## Re-check of my round-1 findings

| id | sev | status | evidence |
|---|---|---|---|
| F1 allowlist from working tree | blocking | RESOLVED | § Fingerprints step 5 builds the allowlist from `git ls-tree -r HEAD` and `git show HEAD:<path>`. Part 5 test 7 stages a consumer phrase into `skills/**/SKILL.md` and expects a `fingerprint` finding. |
| F2 `scripts/check` unsets `GIT_INDEX_FILE` | blocking | RESOLVED | § Module layout: `.githooks/pre-commit` runs `privacy check --staged` directly, with the index env intact. `scripts/check` runs the privacy check before the `unset`. No test covers `commit -a` or `commit <path>`; see F13. |
| F3 measurement not reproducible and not discriminating | major | PARTIAL | The vacuous table is gone and the test is now required. The test is still vacuous. Step 1 copies `skills/skill-chanchi-verify/SKILL.md` into the fixture. Step 2 builds the allowlist from `skills/` and `agents/`, so the copied shingles are removed by construction. Step 3 leaves only the unique private paragraph, which matches nothing in `git ls-files`. The result is identical for every `N`, so it does not justify `N = 8`. The allowlist is `skills/` and `agents/` only, but step 4 scans README, `AGENTS.md`, `docs/` and tests, and a consumer item that quotes those would match. The measurement never uses such a fixture. |
| F4 stand-in collisions, no exemption | major | PARTIAL | An exemption set now exists: `privacy.py`, its tests, this design and renamed fixtures. Two gaps remain. First, it offers an either/or for `FEATURE_MAP.md` ("rename ... or list those lines") and does not decide. Second, it misses about 13 other committed files; see F14. |
| F5 coverage gaps | major | RESOLVED | § Scan limits states that commit messages, branch names, fast-forward merges and hooks that are not wired are limits. `--range` and `--tracked` exist and run in `scripts/check` and `pre-push`. Renames are covered through `name-status`. Part 4 states that the untracked scan covers stand-ins only. Minor leftovers: how `--range` behaves per commit, and a branch with no upstream, are unspecified. |
| F6 `-U0` normalization undefined | major | RESOLVED | § Diff and rename scope: take the staged post-image with `git show :path`, strip fence markers only, map shingles to lines, and report only shingles that touch an added line. Step 1 of § Fingerprints is still loosely worded ("from structure counts where needed"); see F15. |
| F7 `privacy_leak` envelope | major | RESOLVED | `findings`, `counts` and `scan_warnings` now sit under `error.details`. Exit 2 is stated. `privacy_leak` is registered in `ERROR_CODES`. `errors.py` maps every code except `internal` to exit 2, so this matches. |
| F8 `--sha256` flow incomplete | major | PARTIAL | Resolved: the SYNC-missing error, path and symlink rules, refusals, and round-flag rules. Still open: (a) the document can change after open, and no re-hash happens at `vote` or `close`. Decisions marks "unchanged" as Confirmed, and the limit is not stated. (b) Contradiction: § Reports says `vote` and `close_round` "do not ... interpret `subject_at`", yet `--report` must be a regular file under `SYNC/reviews/<topic>/` "for `subject_at` starting with `sha256:`". That check needs `subject_at`, so `vote` must read it. (c) The topic rule is "first component after `reviews/`", so for `--ref reviews/x.md` it is `x.md`, not `x`. The fallback applies only when there is no `reviews/` prefix, so the rule is ambiguous. (d) No worked open/launch/vote/close/round sequence is given. |
| F9 corpus exclusion mechanism | minor | RESOLVED | Detection by `projects.main_worktree()` against the locator is specified. Part 5 test 8 covers an unregistered checkout and a linked worktree. |
| F10 hook performance and side effects | minor | RESOLVED | `pre-commit` runs only the privacy check. The check opens the DB read-only (`db.py` already uses `mode=ro` at line 259), never scans, and fails closed on `database_busy`. |
| F11 test plan and exit-signal mapping | minor | PARTIAL | Tests are now `--staged`, test 7 was added, and the zero-FP test is required. Still missing: a regression test for the F2 case (`git commit -a` and `git commit <path>` through the real hook in a temp repo), and a test for the `--text LABEL` mode. |
| F12 item path rule precision | minor | RESOLVED | § Path matching derives roots from `DEFAULT_ROOTS` plus `project_item_dirs` and normalizes segments. |

## New findings

**F13 — minor — No test for the `GIT_INDEX_FILE` hook case.** Evidence: Part 5 and the Test plan contain no commit through the hook with `-a` or a path argument. The blocking round-1 defect was closed by wiring only. Fix: add one temp-repo test that runs `git commit -a` and `git commit <path>` with the real `pre-commit` hook and stages a stand-in or synthetic leak.

**F14 — major — The stand-in rule fires on about 13 already-committed files, and the design neither mentions this nor exempts them.** Evidence: `git grep -l -iE "project[ _-][abc]([^a-z]|$)|proyecto [abc]\b|proyecto consumidor [abc]|consumer project [ab]\b" b29c6be -- . ':!docs/designs/private-work-guard*'` lists `FEATURE_MAP.md`, `docs/designs/continuous-improvement.md`, `docs/designs/continuous-improvement.brief.md`, five files under `docs/designs/reviews/`, two files under `docs/superpowers/plans/`, and `tests/test_adoption.py`, `tests/test_inventory.py`, `tests/test_items_global.py`, `tests/test_propose.py`. The `tests/` files are probably covered by the "its tests" exemption, but that is not stated. Rule (b) runs on all text in `--tracked` mode. `scripts/check` uses `--tracked` when the index is empty, and CI uses it too, so the first run fails on existing public docs. Any later edit to those docs would also fire in `--staged` mode. Fix: either rewrite the existing hits, or add a path-level or baseline exemption for them, and say which in the design. Also state whether the exemption covers every `tests/**` file.

**F16 — major — The fingerprint index has no stated storage, and the text contradicts the read-only check.** Evidence: `project_items` (migration 006) holds `sha256`, `lines`, `path`, `description` and no content or shingles. The design says the check "never calls `inventory.scan` or writes `CHANCHI_DB`" and "loads existing `project_items` rows". But § Fingerprint index build says the index reads consumer bytes "at scan time (outside the check)", yet lists no table, column or migration to hold shingles. As written, the index must be built at check time by reading each consumer's files from its registered root. That is not "outside the check", and it is not stated or specified. It also changes the performance and failure behaviour, for example a project root that has gone missing (`project_missing` is mentioned only in `scan_warnings`). Fix: pick one. Either add a migration plus a template.db regeneration (the AGENTS.md rule) that stores shingle hashes, and have `items scan` write them, or state that the check reads consumer files directly at check time, read-only. Then update the Module layout, the Rejected alternatives and the Test plan to match.

**F15 — minor — Normalization step 1 is ambiguous.** Evidence: "strip YAML frontmatter delimiters and ATX headings from structure counts where needed ... Allowlist construction may strip more aggressively from committed blobs." The two sides (corpus and candidate versus allowlist) may normalize differently, which could leave residual false positives or misses. Fix: give one normalization function, used for the corpus, the candidates and the allowlist.

## Checks that passed

- The design names no real user project and quotes no private content. The stand-in strings listed are the closed pattern set itself. There is no home path.
- The Adopt / Adapt / Avoid section is present.
- Part 3 pointer text is short and stays within the `AGENTS.md` budget.
- The removal of chanchi's own project from the corpus is supported: its item paths are public. The allowlist from `skills/` and `agents/` is plausible but, per F3, not backed by evidence.

## Counts of open findings

- blocking: 0
- major: 4 (F3 PARTIAL, F8 PARTIAL, F14 new, F16 new). F4 is PARTIAL at major, but its remaining gap is covered by F14, so it is not counted twice.
- minor: 3 (F11 PARTIAL, F13 new, F15 new)

The verdict is FAIL because four majors are open. Two are new (F14 and F16), and F16 means the central mechanism (fingerprint storage) is not specified.
