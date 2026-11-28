VERDICT: PASS

Subject `feat/private-work-guard` at `f17f463` (`76a5d4d..f17f463`). Scratch database only. Round-1 findings F5 and F6 map to deferred C10 and were not reopened. C7–C12 were not reopened.

Checked on a synthetic git repo with one synthetic consumer (a directory item and a single-file agent). Each row is `chanchi privacy check` from that repo. Exit 2 is a leak; exit 0 is clean. Counts are `item_path` / `stand_in_name` / `fingerprint`. The phrase and the stored paths were absent from stdout and stderr.

## Re-check

| id | maps | status | evidence |
|---|---|---|---|
| F1 | C3 | RESOLVED | Repo `diff.mnemonicPrefix=true`. Staged prose with the stored directory item, the eight-word phrase, and a stand-in. The diff the check runs still has a `b/` header (`+++ b/docs/a.md`), not `i/`. `--staged` exit 2, counts 1/1/1: `item_path` line 1, `fingerprint` line 2, `stand_in_name` line 3. |
| F2 | C4 | RESOLVED | Staged `The notes live at <stored dir>.` exit 2, `item_path` 1, line 1. Staged `See <stored agent file>.` exit 2, `item_path` 1, line 1. |
| F3 | C5 | RESOLVED | Staged `.md` whose eight consumer words are separated by `#`. `--staged` exit 2, `fingerprint` 1, line 1, `match_sha256` equal to the phrase hash. |
| F4 | C6 | RESOLVED | Phrase committed, then `git rm --cached` on that path. Index listing of the path is empty; `git ls-tree -r --name-only HEAD` still lists it. `--tracked` exit 2, `fingerprint` 1, same file and line. |

## C1–C6

| id | now | must stay | result |
|---|---|---|---|
| C1 | Staged `.md`, first added line `++ note`, next line the phrase plus a stand-in. Exit 2, counts 0/1/1, both hits on line 2. Added-line set `{1, 2}`. | Same phrase with no `++ note` line. Exit 2, `fingerprint` 1, line 1. | RESOLVED |
| C2 | One index with `docs/my leak.md`, a name containing `"`, and a name containing a tab. Each file is the phrase plus a stand-in. Exit 2, counts 0/3/3. Section count equals raw path count (3/3). Staggered copies of the same three names hit lines 1, 3, and 5. | Ordinary `docs/a.md` still fingerprints (control and C3 ordinary path). | RESOLVED |
| C3 | `diff.mnemonicPrefix=true`: counts 1/1/1 (see F1). `diff.external` set to a script that prints `external`: exit 2, counts 0/1/1, and the script did not run. `diff.noprefix=true` on `b/leak.md`: exit 2, counts 0/1/1, finding file `b/leak.md` lines 1 and 2. All three configs at once, with `++ note`, a space in the name, and `b/leak.md`: exit 2, `fingerprint` 3 on the expected lines; the external script did not run. | `diff.noprefix=true` on `docs/a.md`: exit 2, `fingerprint` 1, file `docs/a.md` line 1. | RESOLVED |
| C4 | Directory sentence and agent-file sentence in F2. | Bare stored directory (no period) exit 2, `item_path` 1. `<stored dir>/SKILL.md.` exit 2, `item_path` 1, line 1. | RESOLVED |
| C5 | Hash-joined phrase in F3. | Leading `# ` heading of the same phrase: exit 2, `fingerprint` 1, line 1. A `## ` heading of the same phrase also exits 2, `fingerprint` 1. | RESOLVED |
| C6 | F4. Command table now says `git ls-tree -r HEAD` (skip gitlinks). `scripts/check` is not in `76a5d4d..f17f463`. | Clean tree before `git rm --cached`: `--tracked` exit 2, `fingerprint` 1. After the cached removal, `--staged` exit 0, counts 0/0/0 (deletion still skipped). A committed gitlink beside the phrase file does not hide it: `--tracked` still `fingerprint` 1. | RESOLVED |

The eight new tests in `tests/test_privacy_check.py` that cover these rows passed (`8 passed`).

## Parser regressions

No new blocking or major finding. On the same synthetic repo, section count matched the raw path count and the phrase stayed on the file and line under test:

| case | result |
|---|---|
| Two hunks: `++ note` replaces line 1, phrase replaces line 5 | `fingerprint` line 5; added lines `{1, 5}` |
| Staged deletion of another file plus a new prose file (phrase on line 3) and a one-line decoy | `fingerprint` only on the new file, line 3; deleted path added-set empty |
| Empty file, binary file, phrase on line 3, one-line decoy | `fingerprint` line 3; empty and binary added-sets empty; pair 4/4 |
| CRLF `++ note` / phrase / stand-in, plus a one-line decoy | hits on lines 2 and 3 |
| No trailing newline, same three lines | hits on lines 2 and 3 |
| Body lines `+++ b/decoy.md`, `--- /dev/null`, `++ note`, phrase, stand-in, plus a decoy | `fingerprint` line 4, stand-in line 5 |
| Body line `diff --git a/x b/x` then the phrase, plus a decoy | `fingerprint` line 2; pair 2/2 |
| Insertion of a `--- keep` line and the phrase at lines 2–3 of an existing file | `fingerprint` line 3; added lines `{2, 3}` |
| Detected rename `R052` (`old.md` → `new.md`) with the phrase as the only added line | raw entry is destination only; added line `{4}`; `--staged` exit 2, `fingerprint` `new.md:4` |
| Low-similarity rewrite that git stores as delete plus add | `fingerprint` on the new path, line 4; pair matched |
| Pure rename, no content change | `--staged` exit 0 (no added lines); `--tracked` still `fingerprint` 1 on the HEAD path |
| Symlink plus phrase on line 4 plus a decoy | `fingerprint` line 4; pair 3/3 |
| Staged gitlink plus phrase on line 3 | `fingerprint` line 3; pair 2/2. With `diff.ignoreSubmodules=all` the gitlink drops out of both raw and patch together (pair 1/1) and the phrase still hits line 3 |

## New findings

| id | severity (blocking/major/minor) | where | problem | evidence | fix |
|---|---|---|---|---|---|
| | | | | | |

## Counts

Open findings that count: blocking 0, major 0, minor 0. C7–C12 excluded. Round-1 F1–F4 are RESOLVED. No new finding.
