VERDICT: FAIL

Audit 21 round 3, seat 1. Subject: `docs/designs/private-work-guard.md` at `cf806b2` (Revision 3), read with `git show`. No operational database used; `SYNC/` not read. I read only my own round-2 report.

## Re-check of my round-2 findings

| id | sev | status | evidence |
|---|---|---|---|
| F3 measurement vacuous / not discriminating | major | OPEN (changed shape) | The fixture now copies a paragraph from committed prose outside `skills/` and `agents/` (README or a design doc) and the test scans every path in `git ls-files` at `HEAD` for zero findings. The copied paragraph is a consumer shingle and is also in the scanned tree, and it is not in the allowlist, so the file it came from always matches in `--tracked` mode. Zero hits is reachable only when `N` exceeds the paragraph length, so `N` is set by the fixture, not measured. "Smallest `N >= 8` with zero hits" is therefore arbitrary, and the zero-FP claim in the brief is not shown. The design also does not say what "added line" means in `--tracked` mode, where there is no diff (§ Diff scope speaks only of staged lines). If every line counts, any consumer item that quotes public README/AGENTS/docs text makes `scripts/check` fail on a clean index. Allowlist covers only `skills/` and `agents/`, so this is a real false-positive class and not a fixture artifact. Fix: either (a) allowlist all committed `HEAD` text (so public prose can never match), and drop the README paragraph from the fixture, then measure `N` with a fixture that copies only non-public text plus public text, expecting zero; or (b) keep the allowlist and state that `--tracked` skips `fingerprint` (staged only), and the measurement test asserts that public-prose copies are reported only when staged. State which. |
| F4 stand-in exemptions | major | RESOLVED | § Rules decides: rename placeholders in `FEATURE_MAP.md` and four test modules, no either/or. `git grep` of the pattern set over `src tests skills agents README.md AGENTS.md FEATURE_MAP.md scripts .githooks` returns exactly `FEATURE_MAP.md`, `tests/test_adoption.py`, `tests/test_inventory.py`, `tests/test_items_global.py`, `tests/test_propose.py`: the list in the design. |
| F8 `--sha256` flow | major | PARTIAL | Resolved: (b) the contradiction is gone (`vote`/`close` do not read `subject_at`; reports are copied by the skill after close); (c) `--ref` must match `reviews/<topic>/<file>`; (d) test 6 gives open, vote, close, round. `audit_rounds.subject_at` is `TEXT NOT NULL` with no CHECK (`005_audits_and_families.sql:51`), so `sha256:<hex>` fits. Still open: (a) the document can change after open and there is no re-hash at `vote`/`close`; the design neither handles nor lists it under Limits. Minor in practice (round 2/3 re-hash through `--sha256`), but counted at original severity as PARTIAL. Fix: one sentence in Limits. |
| F11 test plan | minor | PARTIAL | Part 5 still has no `git commit -a` / `git commit <path>` test through the real hook (see F13), and `--text` is declared outside the exit signal, which is acceptable. |
| F13 no test for `GIT_INDEX_FILE` case | minor | OPEN | Part 4 asserts only that `.githooks/pre-commit` contains the invocation; no temp-repo commit through the hook. Fix: one test with `core.hooksPath` pointing at a copy of `.githooks`, running `git commit -a` and `git commit <path>` with a stand-in leak and expecting a non-zero commit. |
| F14 stand-ins on committed files | major | RESOLVED | `--tracked` does not scan prose for stand-ins; added-line rule in staged mode; renames listed (see F4). Limits states it. |
| F15 normalization ambiguity | minor | RESOLVED | § Fingerprints defines one function for corpus, candidate and allowlist. |
| F16 fingerprint storage | major | RESOLVED | § Index build: check-time read from each project's registered root, no new table, `project_missing` warning, Rejected alternatives and Decisions updated. |

## New findings

**F17 — minor — `--tracked` is nearly inert in CI.** With no operational database, `item_path` and `fingerprint` are skipped (`corpus_empty`) and stand-ins are not scanned in `--tracked` mode, so CI's privacy step can only check paths. The Limits section states the empty-corpus case but not this consequence for `--tracked`. Fix: say so plainly; the enforced lines are the local hook and `scripts/check`.

## Checked and fine

- Interfaces: `privacy_leak` under `ERROR_CODES` with exit 2, `leaf(..., project=False)`, read-only DB open, `corpus_empty`/`project_missing` warnings, JSON only. They fit existing conventions.
- Gaps (merges, rename, untracked, hooks off, commit messages) are addressed or stated in Limits; `pre-merge-commit` calls `scripts/check`, which runs the dirty-index `--staged` mode.
- No real user project or home path is named; stand-ins quoted are the closed pattern set. Adopt/Adapt/Avoid is present. AGENTS.md is 142 lines, so one short paragraph fits the 150 budget.
- Dropping chanchi's own project from the corpus is supported (its item paths are public). The `skills/`+`agents/` allowlist is plausible but is not shown necessary or sufficient (F3).

## Counts of open findings

- blocking: 0
- major: 2 (F3 OPEN, F8 PARTIAL)
- minor: 3 (F11 PARTIAL, F13 OPEN, F17 new)

Verdict FAIL because the central zero-false-positive measurement is still circular (F3). F3 has a small fix (a one-line scope decision plus a different fixture); F8 is one sentence.
