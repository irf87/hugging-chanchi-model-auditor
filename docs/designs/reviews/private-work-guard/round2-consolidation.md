STATUS: COMPLETE

Subject: `docs/designs/private-work-guard.md` at `b29c6be` (Revision 2). Seats: s1 FAIL, s2 FAIL, s3 PASS WITH FIXES. No repository file was edited. `SYNC/` was not read. No `chanchi` command was run, so `S4.db` was not created. Multi-seat claims below are VERIFIED unless marked UNVERIFIED.

## Consolidated findings

| id | sev | lone | merges | statement | decision | fix |
|---|---|---|---|---|---|---|
| C1 | blocking | no | s1:F4, s1:F14, s2:F2, s3:F13 | `stand_in_name` on full text plus `--tracked` on an empty index fails on text already committed. | — | Added-line stand-ins for `--staged`/`--range`; grandfather the 11 docs; one decision for `FEATURE_MAP.md` and the four tests. |
| C2 | blocking | no | s2:F3, s3:F12 | Opening the DB only when `CHANCHI_DB` is set skips `item_path` and `fingerprint` on a normal commit and in CI. | — | Open `db.operational_path()` read-only when the file exists; do not bootstrap. |
| C3 | major | no | s1:F3, s2:F6, s3:F3 | The tree test copies one allowlisted skill plus a unique paragraph, so it passes at every `N`; failure says "lower `N`"; Decisions says Confirmed; the "6 file items" label is wrong. | — | Quote a discriminating run, or stop calling `N` confirmed. On failure, raise `N`. Say 6 directory items. |
| C4 | major | no | s1:F15, s2:F6, s3:F3 | Corpus, candidate, and allowlist do not share one normalization function. | — | One function for all three. Delete "where needed" and "may strip more aggressively". |
| C5 | major | no | s1:F16, s2:F11 | The index is "built at scan time, outside the check", but `project_items` stores no shingles and the check must not scan or write. | — | The check reads consumer files at check time, in memory, read-only. No new table. |
| C6 | major | no | s1:F8, s2:F8 | `vote`/`close_round` are "unchanged" and also must enforce a `SYNC/reviews` report path; launch lines do not match `harnesses.launch`. | — | Leave vote/close unchanged. Final reports move after the round. Launch uses `prompt` and `add_dirs`. |
| C7 | major | yes | s2:F7 | `scripts/check` never specifies `--staged`, so `pre-merge-commit` skips the staged merge result; `@{u}` and per-commit `--range` are unspecified; staged paths skip `stand_in_name`. | confirmed | If the index is dirty, `--staged`; otherwise `--tracked`. Run `stand_in_name` on added/renamed paths and symlink targets. |
| C8 | blocking | yes | s2:F4 | Clean success omits `counts`/`scan_warnings`; the probe is `--counts-only` with no mode; non-fingerprint rules have no `detail`; `leaf("check")` adds `--project`. | confirmed (one slice rejected) | Always emit `counts` and `scan_warnings` for `--counts-only` and whenever a warning exists. Probe: `--tracked --counts-only`. `project=False`. Per-rule `detail`; `match_sha256` only for `fingerprint`. |
| C9 | blocking | no | s2:F4, s3:F14 | `--format text` is specified as one line, and `pre-commit` requests it, but `_emit` dumps keys through `render_text`. s3 rated this clause minor. | — | Drop the custom line and use JSON, or branch `_emit` for `privacy_leak` and test it. |
| C10 | minor | yes | s2:F10 | `privacy.py` imports omit `sync` while every mode refuses `SYNC/` paths; L33 cites generated wrappers; L160 and L191 name different `AGENTS.md` sections. | confirmed (layer-test slice rejected) | CLI refuses a path under `sync.sync_dir()` before `privacy.py`. Drop "generated wrappers". One paragraph in § Items and Other Projects. |
| C11 | minor | yes | s2:F12 | Counts-only privacy is checked on stdout only; `git show :path` is unspecified for deletions; L84 says "a prefix segment" and L98 says `stored_path/`. | confirmed | Assert stdout and stderr. Skip `D`, mode `160000`, and non-UTF-8. Use the L98 wording in L84. |
| C12 | minor | yes | s1:F11, s1:F13 | No test runs `git commit -a` or `git commit <path>` through the hook, and none covers `--text`. | confirmed | State that both commit forms exec the same `--staged` hook line. `--text` stays outside the exit signal. |

### Lone decisions

**C7 — confirmed.** VERIFIED. Design L155 names `--range` (from upstream) or `--tracked` when the index is empty, and does not name `--staged`. L158 says `pre-merge-commit` scans the staged merge result. L279 does not list `.githooks/pre-merge-commit`. The hook is `exec scripts/check` (`.githooks/pre-merge-commit:3`). In a temp repo with `merge.ff=false`, a `pre-merge-commit` hook printed `STAGED=f.txt` while `HEAD` was still the pre-merge commit, and `@{u}` printed `fatal: no upstream configured`. The merge commit appeared only after the hook returned. This branch prints the same upstream error (`docs/private-work-guard`). `.github/workflows/check.yml:9` uses `actions/checkout@v4` with no `fetch-depth`. The action README says "Only a single commit is fetched by default" and `fetch-depth` "Default: 1" (https://github.com/actions/checkout/blob/v4/README.md). L65 says "the same rules on each commit" and does not say how findings combine. L100 step (1) runs `item_path` only. s1:F5 (resolved) already noted the upstream and per-commit gaps. s3:F1's RESOLVED is rejected in Contradictions.

**C8 — confirmed, one slice rejected.** VERIFIED. L116 success is `{ "ok": true }`. L71 requires `counts` and `scan_warnings` on `--counts-only` success and failure. L76 puts `corpus_empty` on a clean run that skipped rules (a) and (c). L236's probe is `privacy check --counts-only` with no mode; L63 defaults that to `--staged`. L112's only `detail` is `"sequence matches a consumer item"`, under `### Fingerprints`. L149's text line always prints `match_sha256`. L154 is `leaf check` with no `project=False`. `leaf()` defaults `project=True` and adds optional `--project` (`cli.py:633-636`, `657-659`). Rejected slice: the five modes are already mutually exclusive (L59-67). Do not add a second grouping.

**C10 — confirmed, one slice rejected.** VERIFIED. L153 imports `inventory`, `projects`, `db`, `errors`. L66 refuses `SYNC/` paths in every mode. `sync.sync_dir()` is the locator (`sync.py:52-55`). The design never says which module calls it. `cli.py` already imports `sync`. Generated item text is skipped (`inventory.py:296-297`, `324-325`), so L33's "generated wrappers" are not corpus paths. L160 puts the `--no-verify` sentence in § Working Conventions. L191 and the brief (L25-29) put the pointer in § Items and Other Projects. `wc -l AGENTS.md` is 142; `tests/test_rules_budget.py:8` budgets 150. Rejected slice: `tests/test_layers.py` allow-lists `inventory` and `adoption` only. A new `privacy.py` does not fail that file. Round-1 C22 rejected the same claim.

**C11 — confirmed.** VERIFIED. L218 says "no private text in stdout". `ChanchiError` is emitted on stderr (`cli.py:997-999`). L100 loads `git show :path` for each staged tracked path. In a temp repo, `git diff --cached --name-status` printed `D a.txt` and `git show :a.txt` printed `fatal: path 'a.txt' does not exist (neither on disk nor in the index)`. L84 says "or a prefix segment". L98 says "starts with `stored_path/`".

**C12 — confirmed.** VERIFIED. Part 5 (L214-221) and the test plan (L249-257) name `--staged`, `--counts-only`, the hash round trip, the `HEAD` allowlist, and worktree exclusion. They do not name `git commit -a`, `git commit <path>`, or `--text`. Part 4 checks that `pre-commit` invokes `privacy check --staged`. L156 is that direct exec.

### Multi-seat evidence

**C1.** VERIFIED. `git grep -l -i -E 'project[-_ ][abc]([^a-z0-9]|$)|proyecto [abc]([^a-z0-9]|$)|proyecto consumidor [abc]|consumer project [ab]' b29c6be` excluding the design file lists 16 paths. Eleven are unnamed by L96: the brief, both `continuous-improvement` docs, five files under `docs/designs/reviews/`, and both files under `docs/superpowers/plans/`. L96 leaves `FEATURE_MAP.md` and the tests as rename-or-list (`tests/test_adoption.py`, `tests/test_inventory.py`, `tests/test_items_global.py`, `tests/test_propose.py`). L155 uses `--tracked` when the index is empty. CI runs `scripts/check` on a clean checkout (`.github/workflows/check.yml:14`). s1's "~13" used a pathspec that also hid the brief. s2's "17" counts one extra path. The design file is named in the exemption.

**C2.** VERIFIED. L76 opens the database only when `CHANCHI_DB` is set, and skips rules (a) and (c) when the path is unset. `operational_path()` falls back to the XDG data file when the variable is unset (`db.py:19-24`). L156 does not set the variable. `open_operational()` calls `bootstrap` (`db.py:251-253`). The existing read-only pattern is `operational_path().exists()` then read (`cli.py:524-531`). `_read_version` uses `?mode=ro` (`db.py:259`). `connect()` sets `busy_timeout = 5000` (`db.py:71`) and is not the read-only opener.

**C3.** VERIFIED. L231 copies `skills/skill-chanchi-verify/SKILL.md` plus a unique paragraph. L232 builds the allowlist from `skills/` and `agents/` at `HEAD`, so the copied boilerplate is removed and the private paragraph is absent from `git ls-files`. A W-word window has `W-N+1` shingles; lowering `N` adds shingles. L236 says "lower `N`". L264 marks `N = 8` Confirmed after the test is green, and the design quotes no run. The brief (L42-43) requires the design to show zero false positives. `inventory.walk(Path("."), list(DEFAULT_ROOTS))` returned 6 directory items, all `agents/agent-chanchi-*`. `walk` on `skills` + `agents` returned 13 directory items. `inventory.py:8-10` stores a directory item as the directory. L265 says "13 dir items vs 6 file items". `git ls-tree -r HEAD -- skills agents` lists 7 `SKILL.md` and 6 `AGENT.md`.

**C4.** VERIFIED. L104: strip frontmatter and ATX headings "from structure counts where needed"; "Allowlist construction may strip more aggressively".

**C5.** VERIFIED. `project_items` columns are id, project_id, kind, name, path, sha256, lines, description, scanned_at (`migrations/006_items.sql:14-25`). L76 forbids `inventory.scan` and writes. L110 reads bytes "at scan time (outside the check)". L279 lists no migration. s1 offers a shingle table or a check-time read. s2 specifies the check-time read. Recommendation: the check-time read (Simplifications).

**C6.** VERIFIED. L185 sentence 1: `vote` and `close_round` do not re-hash or interpret `subject_at` (unchanged code paths). Sentence 2: for `subject_at` starting with `sha256:`, `--report` must be a regular file under `SYNC/reviews/<topic>/`. `vote()` stores the report string and does not read `subject_at` or test that the file exists (`audits.py:495-531`). `skills/skill-chanchi-audit-rounds/SKILL.md:23` keeps reports in private scratch paths until every active seat has voted. `harnesses.launch` takes `prompt` and `add_dirs` (`harnesses.py:83-92`). `audits.py:216-224` calls it with `add_dirs=(REPORT_DIR,)`. `open_audit`'s payload (`audits.py:375-383`) has no `report_dir`. Topic clause (s1 only), VERIFIED: L185 takes the first component after `reviews/`, and strips the extension only when `--ref` has no `reviews/` prefix, so `--ref reviews/x.md` yields topic `x.md`. Rejected slices of s1:F8: the no-rehash limit is stated at L185 and L269; Part 5 test 6 is an open/vote/close/round sequence. s3:F11's RESOLVED is rejected in Contradictions.

**C9.** VERIFIED. L149 specifies `path:line: rule=CODE fix="..." match_sha256=HEX`. L156 passes `--format text`. `_emit` sends text through `render_text` (`cli.py:977-981`), which prints `key: value` lines (`render.py:6-9`). A `ChanchiError` has no `markdown` string, so the `md` branch does not apply. Highest severity is blocking because this clause is inside s2:F4. s3:F14 rates it minor.

## Contradictions

**Pre-merge scan.** s3:F1 says `pre-merge-commit` scans the staged merge result and marks the publish path resolved. s2:F7 says L155 never runs `--staged`, so that hook skips the merge result. Resolution: s2. L158 states the intent. L155, L279, and `.githooks/pre-merge-commit:3` do not implement it. The temp-repo hook above saw a staged path and a `HEAD` that was not yet the merge commit. An empty `@{u}` range cannot see that staged blob.

**Hash-subject reports.** s3:F11 quotes both L185 sentences and marks the flow resolved. s1:F8 and s2:F8 say those sentences contradict each other, the scratch-report rule, and `harnesses.launch`. Resolution: s1 and s2. Applying sentence 2 requires reading `subject_at`. `vote()` does not. The skill still isolates reports until every seat has voted. Launch lines have no `--ref` or `--sha256` parameter.

**Stand-in file counts.** s1 about 13 (pathspec also excluded the brief), s2 17, s3 11 unnamed docs plus `FEATURE_MAP.md` and four tests. Resolution: 16 tracked hits besides the design file; 11 of those docs are outside L96; the map and the four tests are the undecided rename-or-list. Same defect, s2's blocking severity.

**Finding fields.** s3:F5 says `detail` and `match_sha256` are specified. s2:F4 says they are unspecified for `item_path` and `stand_in_name`. Resolution: both, on different rules. The fingerprint sentence and the no-echo rule are specified. The other two rules have no `detail`, and a shingle hash does not apply to them.

**Index storage.** s1:F16 accepts either a shingle migration or a check-time read. s2:F11 accepts only the check-time read. They agree the current sentences cannot be implemented. Recommend the check-time read: it needs no migration and no `template.db` regeneration, and a missing root becomes `project_missing`.

## Simplifications

The invariant is: content derived from registered consumer projects cannot be committed here by default, and is caught when tried. Anything beyond that can be narrowed.

- **C1.** Report `stand_in_name` only on a line added in the diff (the fingerprint intersection rule). Do not fail `--tracked` on the 11 historical docs. Pick rename for `FEATURE_MAP.md` and the four test modules, and delete the "or list those lines" branch. Already-committed placeholders stay in history; a new use is still caught.
- **C2.** No drop. Skipping the operational database drops rules (a) and (c) on every real commit. The small fix is the read-only open.
- **C3.** Do not delete the measurement; the brief (L42-43, L83-84) requires it in the design. Narrow the frozen number: the test selects the smallest `N >= 8` with zero hits, the fixture quotes committed prose outside `skills/` and `agents/`, and failure raises `N`. Correct "6 file items" to "6 directory items". Call the decision Confirmed only with the quoted run.
- **C4.** State one pipeline and stop. No second allowlist strip. s3's steps are enough: drop frontmatter blocks and fence-marker lines, drop ATX marker characters, lowercase, collapse whitespace, map non-letters to spaces.
- **C5.** No shingle table. Read UTF-8 files under the registered root at check time, without following symlinks, and warn `project_missing` if the root is absent.
- **C6.** Keep `vote` and `close_round` as they are. Delete the vote-time `SYNC/reviews` existence check. Private scratch reports stay valid until the round closes; the skill then copies them to `SYNC/reviews/<topic>/`. Put the hash subject in the launch `prompt`. Pass `add_dirs` for the seat report dir and the sync root (`opencode` ignores `add_dirs`, which the code already states). Return `report_dir` from `audit open`. Require `--ref` to match `reviews/<topic>/<file>` where `<topic>` is one component with no dot.
- **C7.** Drop `--range`. Dirty index → `--staged`; clean index → `--tracked`. A full-tree scan covers a shallow CI checkout and a branch with no upstream, and it covers every commit a range would have covered.
- **C8.** One payload shape: `counts` and `scan_warnings` on every `--counts-only` result and on any run that has a warning; `findings` only when the command fails. No second success envelope.
- **C9.** The brief requires JSON and a failure that names the file, the rule, and the fix. The custom text line is extra. Delete L149's line format and the `--format text` on `pre-commit`. Default JSON closes the finding.
- **C10.** Drop the wrappers phrase. One `AGENTS.md` paragraph, in § Items and Other Projects, including the `--no-verify` sentence. Refusal of `SYNC/` stays in `cli.py`. No new `test_layers.py` rule.
- **C11.** Three limit sentences. No new mode.
- **C12.** The hook line is the regression test for both commit forms. `--text` is ad hoc and outside the exit signal (brief L100-103). No new temp-repo test.

## Counts

- blocking: 4 (C1, C2, C8, C9)
- major: 5 (C3, C4, C5, C6, C7)
- minor: 3 (C10, C11, C12)
- lone confirmed: C7, C8, C10, C11, C12 (C8 and C10 each have one rejected slice)
- lone rejected as a whole finding: none
- seat verdicts: two FAIL, one PASS WITH FIXES

C9 is blocking because s2 included that clause in blocking F4. s3 rated the same clause minor. The simplification closes it by deleting the extra format.
