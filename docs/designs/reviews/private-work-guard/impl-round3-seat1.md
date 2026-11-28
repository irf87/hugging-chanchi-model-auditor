VERDICT: PASS

Audit 22, round 3, seat 1. Subject: `feat/private-work-guard` at `e2513e9` (fix = `f17f463..e2513e9`, `_added_lines` and `_scan_staged`). Scratch DB and SYNC under my report dir; synthetic phrases only; no SYNC read; subject unedited (worktree clean). Experiments: `x/test_exp.py`, which reuses the test helpers.

## N1 status: RESOLVED

The fix gives each raw entry a span of 2 sections for `T` and 1 for anything else. On a total mismatch every entry maps to `None`, and `_scan_text` treats `None` as "scan the whole post-image". The empty-map fail-open is gone, and one bad section no longer drops the other files.

Evidence (`uv run pytest x/test_exp.py`, 7 passed; `tests/test_privacy_check.py`, 36 passed):

| case | staged | result |
|---|---|---|
| symlink to regular file (`T`) holding phrase and `<stand-in>`, plus `docs/b.md` with the same | `git diff --cached --raw` shows `T link.md` | exit 2, fingerprint 2, stand_in 2, files `docs/b.md` and `link.md` (before the fix: 0) |
| regular file to symlink (`T`), plus `docs/b.md` | `T link.md` | exit 2, fingerprint 1, stand_in 1 (`docs/b.md`; a symlink post-image has no text and is skipped, correctly) |
| mix: `T` + pure `R` + `D` + `M` + `chmod +x` mode-only + binary `M` + empty `A` + `A` + `A` | all in one commit | exit 2, fingerprint 4, stand_in 4, files `docs/zz.md`, `link.md`, `mod.md`, `new.md` (all of them) |
| `T` plus `R` with edit | | exit 2, fingerprint 2, files `a_link.md` and `new.md` |
| `T` plus a staged submodule add (gitlink) | | exit 2, fingerprint 1, file `link.md` |
| file to submodule (`T` with gitlink post-image) plus `docs/b.md` | | exit 2, fingerprint 1, file `docs/b.md` |
| forced mismatch (unit): `_added_lines` with 1 section for 2 entries, and with empty input | | `{a: None, b: None}` both times |
| forced mismatch (end to end): `_diff_sections` patched to return `[]` | two files with a leak | exit 2, fingerprint 2, stand_in 2, so the fallback scans every file |

C1–C6: the whole `tests/test_privacy_check.py` passes (36), including the C1 `++` header, C2 special-path, C3 diff-config and C4–C6 tests.

## Silent-wrong-file path check

Pairing stays positional. A mismatch that is not a type change falls into the whole-file fallback, which over-reports rather than under-reports. The one theoretical gap would be a count that matches by coincidence while the sections are misaligned (for example a `T` entry that git renders as one section while another entry renders as three). I did not find such a case, because every other status I tried (`R`, `D`, `M`, `A`, binary, mode-only, empty, gitlink) renders exactly one `diff --git` section. This is not a finding.

## New findings

None blocking or major. N2 and C7–C12 are deferred and out of scope.

## Open counts (deferred items excluded)

blocking 0, major 0, minor 0.
