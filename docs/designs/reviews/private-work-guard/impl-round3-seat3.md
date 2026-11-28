VERDICT: PASS

N1: RESOLVED. On `e2513e9` a staged type change (`T`) keeps both of its patch sections, and a section-count mismatch maps every entry to a full post-image scan. The type-changed file and the other added file are both caught. Scratch database only. Git 2.49.0. `tests/test_privacy_check.py`: 36 passed.

| id | severity (blocking/major/minor) | where | problem | evidence | fix |
|---|---|---|---|---|---|
| | | | | | |

## N1

The previous parser stored an empty line set for every path when `git diff --cached -U0` had a different number of `diff --git` sections than raw entries. A type change emits two sections, so one `T` plus one add made that map empty for both files.

Checked with `_scan_staged` on synthetic repos. Exit evidence is the finding list. The eight-word phrase hash matches on every fingerprint below. The phrase and the stand-in text are absent from the finding records.

| case | raw | sections / spans | added lines | findings |
|---|---|---|---|---|
| Symlink → file, then `docs/other.md` | `T` `100644` `docs/link.md`, `A` `docs/other.md` | 3 / 3 | link `{1, 2}`, other `{1}` | fingerprint `docs/link.md:1`; stand-in `docs/link.md:2` (`<stand-in>`); stand-in `docs/other.md:1` (`<stand-in>`) |
| Same shape, other file first; phrase on line 4, `<stand-in>` on line 2 | `A` then `T` | 3 / 3 | other `{1, 2}`, link `{1, 2, 3, 4, 5}` | fingerprint line 4; stand-ins line 5 and line 2 |
| File → symlink, target `<stand-in>`, other file `<stand-in>` on line 2 | `T` `120000` `docs/link.md`, `A` `docs/other.md` | 3 / 3 | link `{1}`, other `{1, 2}` | stand-in `docs/link.md:1`; stand-in `docs/other.md:2` |
| Same shape, other file first, `<stand-in>` on line 1 | `A` then `T` | 3 / 3 | other `{1}` | both stand-ins, other file on line 1 |

The line-2 stand-in is the check that the other file did not inherit the symlink section (that section only adds line 1). `diff.mnemonicPrefix=true`, `diff.noprefix=true`, and `diff.external` set together on the first shape still give link `{1, 2}` and other `{1}`. The external-diff script did not run.

`test_privacy_check_staged_symlink_to_file_keeps_both_hits` and `test_privacy_check_staged_file_to_symlink_keeps_other_file` pass on the same two shapes through the CLI.

## Fallback

On a section-count mismatch `_added_lines` maps every entry to `None`. `_fingerprints` and `_stand_in_lines` then scan the whole post-image. An empty set still suppresses those rules; `None` does not. `test_added_lines_mismatch_does_not_silence_files` and `test_privacy_check_staged_section_mismatch_is_not_silent` pass.

A real mismatch: `diff.submodule=log` and `diff.submodule=diff` leave a new gitlink in `--raw` and omit it from the patch. With a `T` and an add, that is 3 sections against span 4. The map is `None` for all three paths. The type-changed prose still fingerprints on line 4 and the other file still stand-ins on line 2. The previous one-section-per-entry zip would have given the type-changed path an empty set and attached its lines to the gitlink, which is not scanned.

`diff.ignoreSubmodules=all` drops the gitlink from raw and patch together. The remaining text file stays paired at `{1, 2}` and is caught.

## Mixes

Spans matched the section count, and the added-line sets matched the `+++` hunks, in each of these. Leaks below were caught on the stated line. A mode-only file whose phrase was already in `HEAD` was not reported. A deleted file was not reported.

| mix | result |
|---|---|
| `T` between two adds; two `T`s (symlink → file and file → symlink) with an add between them | phrase line 4, stand-ins on the other files |
| `T` before and after an `M` whose phrase is only on line 9 | line 4 and line 9 |
| `T`, then a binary add, then that line-9 edit | line 4 and line 9; binary set empty |
| `T`, a deletion, a `chmod +x` mode-only `M`, and an add | line 4 and the add's line 2; mode-only set empty |
| `chmod +x` together with a content edit, plus a `T` | both prose hits |
| symlink → executable `100755`, plus an add | phrase line 4, stand-in line 2 |
| path with a space as the added file, plus a `T` | exact `{1, 2}` on that path |
| file → gitlink (`T` `160000`) plus an add | gitlink skipped; add stand-in line 2; 3 / 3 |
| gitlink → file (`T` `100644`) plus an add | new file lines `{1..5}` fingerprint line 4; add `{1, 2}` |
| cross-path symlink/file swap | git emitted `D`+`A`, not `R`; new prose and the other add caught |
| `diff.renames=copies` plus a `T` | the copy stayed status `A`; phrase caught; `T` still `{1..5}` |
| one index: `T`, binary `A`, mode-only `M`, content `M`, text `A`, `D`, `R076`, gitlink `A`, file→symlink `T` | 11 / 11. Caught: type-changed phrase line 4 and stand-in line 5, edit line 9, add stand-in line 2, symlink target. `R076` lines `{1, 2}` match the hunk oracle |

Replacing a binary blob with UTF-8 prose at the same path is status `M` and a single "Binary files differ" section, so the added set is empty and the phrase is not an added-line hit. The sibling add in that index stayed on `{1, 2}` and was caught. Section count matched, so this is the hunk rule, not an empty map from a mismatch. Not filed.

## C1–C6

These tests in `tests/test_privacy_check.py` passed with the rest of the file:

| id | test |
|---|---|
| C1 | `test_privacy_check_plus_plus_added_line_keeps_later_hits` |
| C2 | `test_privacy_check_staged_special_paths_keep_hits` |
| C3 | `test_privacy_check_staged_ignores_mnemonic_prefix`, `test_privacy_check_staged_ignores_external_diff`, `test_privacy_check_staged_noprefix_keeps_literal_b_path` |
| C4 | `test_privacy_check_item_path_ignores_sentence_period` |
| C5 | `test_privacy_check_hash_joins_are_separate_words` |
| C6 | `test_privacy_check_tracked_reads_head_after_cached_removal` |

Round-1 F1–F4 stay RESOLVED on those tests. F5 and F6 stay deferred with C10 and were not reopened. N2 and C7–C12 were not reopened.

## Counts

Open findings that count: blocking 0, major 0, minor 0. Deferred items excluded. N1 is RESOLVED. No new finding.
