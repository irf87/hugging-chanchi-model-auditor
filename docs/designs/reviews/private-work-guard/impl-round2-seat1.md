VERDICT: FAIL

Audit 22, round 2, seat 1. Subject: `feat/private-work-guard` at `f17f463` (`76a5d4d..f17f463`). Ran `uv run pytest tests/test_privacy_check.py`: 31 passed. Extra experiments are in `x/test_exp.py` (a copy of the test helpers; synthetic repos, scratch DB, no SYNC, no operational DB).

## Re-check of round-1 findings that map to C1–C6

| my id | S12 | status | evidence |
|---|---|---|---|
| F1 | C1 | RESOLVED | The new test `plus_plus_added_line_keeps_later_hits` passes (`++ note` then phrase + `<stand-in>` → fingerprint 1, stand-in 1, line 2). My own extra case (a hunk containing `+++ new2`, `--- gone`, and a staged file whose content is `+++ b/x`, `--- a/y`, `@@ -1 +1 @@`, then phrase + `<stand-in>`) → exit 2, stand-in 1, fingerprint 1. `_hunk_added` counts lines from the `@@` new-line count, so content lines are no longer read as headers. |
| F2 | C2 | RESOLVED | Keys are now the `--raw -z` paths. Test `staged_special_paths_keep_hits` (space, `"`, tab) passes with 3/3. Rename with edit (`R050`), CRLF and no-trailing-newline files, a pure rename plus binary change plus empty new file plus staged deletion in one commit all still report fingerprint 1 and stand-in 1. |
| F3 | C3 | RESOLVED | `_DIFF_CONFIG` and `--no-ext-diff` are passed. Tests for `mnemonicPrefix`, `diff.external` and a literal `b/leak.md` under `diff.noprefix` pass; ordinary noprefix path stays fingerprint 1. |
| F4–F9 | not C1–C6 | not re-opened | Out of scope per the brief. |

## C4–C6 reproduction

- C4: `The notes live at <dir>.` and `See <agent file>.` → `item_path` 1 each; the bare path stays 1 (test passes).
- C5: `#`-joined 8 words → fingerprint 1; a leading `# ` heading stays fingerprint 1 (test passes).
- C6: commit the phrase, `git rm --cached`, `--tracked` → fingerprint 1 (test passes). `ls-tree -r` skips tree entries and `160000` mode is skipped in the loop.

## New findings

| id | severity | where | problem | evidence | fix |
|---|---|---|---|---|---|
| N1 | blocking | `privacy.py` `_added_lines` (`len(sections) != len(paths)` → all-empty map) | The fix pairs `diff --git` sections with `--raw` entries by position, and on any count mismatch it silently returns an empty line map for every file. A staged **type change** (for example a symlink replaced by a regular file) is one `T` entry in `--raw` but two sections in the patch (delete plus add), so the counts differ. Fingerprint and stand-in checks are then skipped for **every** file in that commit, not just the changed one. This is a new fail-open; the round-1 parser handled it. | Synthetic: commit symlink `docs_link.md`, replace it with a regular file holding the phrase + `<stand-in>`, also stage `docs/b.md` with the phrase. `git diff --cached --raw` shows `T docs_link.md` and `A docs/b.md`. `chanchi privacy check --staged --counts-only` → exit 0, `{item_path 0, stand_in_name 0, fingerprint 0}`. Without the symlink swap the same two files give exit 2. | Do not fail open on a mismatch. Key sections by their own path (run `git diff --cached -z --numstat` per file, or `git diff --cached -U0 --no-color -- <path>` per raw entry), or parse the path from each section and fall back to scanning the whole file (treat all lines as added) when it cannot be matched. A mismatch must never mean "nothing added". Add a typechange test. |
| N2 | minor | `_hunk_added` input via `str.splitlines()` | `splitlines` also splits on `\x0c`, `\x1c`-`\x1e`, `\x85`, ` `, ` ` and a lone `\r` inside a line. The extra pseudo-line is counted as a context line, so line numbers after it shift by one and the stand-in on the next line is missed. Pre-existing (the old parser used it too), and the fingerprint still fires. | Staged `a<sep>b\n<phrase>\nProject A\n` with sep in `\x0c`, ` `, `\r`, `\x85`: fingerprint 1, stand_in_name 0 each time. | Split on `"\n"` only in `_diff_sections` and `_hunk_added`. Test with a form-feed line. |

Checked, no finding: renames, pure renames, deletions, binary changes, empty new file, CRLF, missing final newline, and hunk content starting with `+++`/`---`/`@@`.

## Counts of open findings (C7–C12 excluded)

blocking 1 (N1), major 0, minor 1 (N2). C1–C6 are all fixed; N1 is a regression introduced by the pairing approach and should be fixed before merge. I expect PASS WITH FIXES after N1.
