VERDICT: PASS WITH FIXES

Subject: `docs/designs/private-work-guard.md` at `d348071` (Revision 4, 399 lines). Checked by reading the file and re-running cheap facts. `SYNC/` not read. `git status --short` is empty (design committed). `uv run pytest -q`: 1031 passed.

## Fixes 1-4

| id | status | evidence |
|---|---|---|
| Fix 1 measurement | RESOLVED | `N = 8` and threshold 1 are fixed at lines 56, 142-146 and 286. No search for `N` remains: lines 294-296 say "no tree-wide search" and no circular fixture. Detection is covered by the three-case synthetic table (lines 288-292). The pre-merge `--tracked --counts-only` gate that blocks on any hit is at 202-204, 296 and 320. The Decisions rows for `N` and the allowlist are marked **Changed** (lines 328-330). One evidence claim is wrong (see V1). |
| Fix 2 `--tracked` semantics | RESOLVED | Lines 74-75 and 128-132: in `--tracked`, `item_path` and `fingerprint` run on the full `HEAD` text, the allowlist still applies, and `stand_in_name` is not run. Line 115-118: `stand_in_name` is added-lines-only in `--staged`, with history grandfathered. Limits (36-40) state that a CI checkout without a database runs no corpus rule, so the enforcing points are the local hook and `scripts/check`. No contradicting sentence found (line 42 and the Rejected alternatives row agree). |
| Fix 3 `--sha256` subjects | RESOLVED | Lines 219-224: any regular file under the sync root, with `candidate.relative_to(root)` after `resolve()`, and symlinks rejected. Reports still default to `SYNC/reviews/<topic>/` (236-239). Refills: `audit unavailable` carries the same `prompt` identity and `add_dirs` with the sync root (238-239). This fits the code: `_fill` (`audits.py:~214-223`) and `_seat_view` build launches with `PROMPT` and `add_dirs=(REPORT_DIR,)`, and `harnesses.launch` takes both. Test 6 asserts `report_dir` (272-275). |
| Fix 4 re-hash limit and hook test | RESOLVED | Limits 44-46 say the hash is taken at `open` and at each `audit round --sha256`, not at `vote` or `close`. Part 5 test 7 (279-280) and Part 4 (258) commit through the hook with `git commit <path>` and `git commit -a`. Wording and test-design nits are in V2-V4. |

## My round-3 findings

| id | status | evidence |
|---|---|---|
| F3 measurement | RESOLVED | Owner decision applied: `N` fixed, circular fixture removed, zero-FP shown by the operational count-only gate (296). The public-prose false-positive class is accepted and gated (203-204). |
| F4 stand-in exemptions | RESOLVED | Unchanged from round 3 (lines 119-122). |
| F8 `--sha256` flow | RESOLVED | The part still open in round 3, (a) no re-hash at `vote`/`close`, is now in Limits (44-46). The remaining parts were already fine (lines 235-239, 272-275). |
| F11 test plan | RESOLVED | Hook test present (279-280, 321). |
| F13 `GIT_INDEX_FILE` test | RESOLVED | Temp-repo test through the real hook (258, 279-280). See V2 on its wording. |
| F14 | RESOLVED | Lines 115-118 and 42. |
| F15 | RESOLVED | Line 136. |
| F16 | RESOLVED | Lines 152-157. |
| F17 `--tracked` inert in CI | RESOLVED | Limits 36-40. |

## New findings

| id | severity | where | problem | evidence | fix |
|---|---|---|---|---|---|
| V1 | minor | line 329 | Wrong count in the Changed row: it says "13 paths vs 6 under `DEFAULT_ROOTS`". | `git ls-tree -r HEAD -- skills agents` returns 15 files (6 under `agents/`, 9 under `skills/`). `DEFAULT_ROOTS` has 9 entries (`inventory.py:34-44`), not 6. | Replace with "15 files under `skills/` and `agents/` at `HEAD`" and drop the "6" comparison. |
| V2 | minor | lines 258 vs 279-280 | Part 4 says `core.hooksPath` points at a copy of the hooks, Part 5 says at the real `.githooks/`. Also a hook that runs `uv run chanchi` in a temp repo can fail non-zero because `uv` finds no project, which would let the test pass vacuously. | Line 193 hook command; lines 258 and 279. | Pick one wording. Assert that the failure is `privacy_leak` (exit 2 with that code in the output), not just a non-zero exit. Also run the hook with the chanchi project reachable, for example via `--project` or `UV_PROJECT`. |
| V3 | minor | lines 276-280 | Part 5 numbering repeats "7." and the hook test sits after the sentence that closes the list. The `--staged` list covers only some tests; the Part 4 row duplicates the Part 5 test. | Lines 276 and 279. | Renumber (the hook test becomes 9) and keep the test in one place. |
| V4 | minor | lines 74-75 and 45-46 | The `--tracked` table cell breaks across lines, which splits the row in Markdown. The mid-round sentence is muddy: "a new audit round (or a new round with a matching `--sha256`)", where the brief says it must open a new round. | Lines 74-75, 45-46. | Put the cell on one line. Say only that the edited document needs a new `audit round --sha256`, or a new audit if the audit is on a commit. |
| V5 | minor | lines 202-204 | "False positives are expected at N = 8" sits next to "any hit blocks merge". It is consistent with the owner decision but reads as contradictory. | Lines 203-204. | Add "resolve by rewording the committed text or by an allowlist change before merge." |

No blocking or major findings. Revision 4 does not introduce a new blocking or major problem.

## Counts of open findings

- blocking: 0
- major: 0
- minor: 5 (V1-V5), all new this round; all round-3 findings are RESOLVED.
