# Audit 21 — round 3 escalation (round cap)

Subject: `docs/designs/private-work-guard.md` at `cf806b2` (Revision 3). Not degraded: seats
claude:sonnet:medium (anthropic), agy:gemini-4-neon-high:high (google),
cursor:grok-4.7-high-fast:high (xai).

## Trend

| Round | Commit | Votes (s1 / s2 / s3) | Open blocking / major (per seat) | Outcome |
|---|---|---|---|---|
| 1 | 972fbb6 | fail / fail / pass_with_fixes | 2/6, 4/5, 1/5 | rework |
| 2 | b29c6be | fail / fail / pass_with_fixes | 0/4, 3/4, 0/3 | rework |
| 3 | cf806b2 | fail / pass_with_fixes / pass_with_fixes | 0/2, 0/2, 0/3 | escalated (round_cap) |

No seat disputed the direction. Round 3 had no blocking findings; the open majors converge on:

1. The zero-false-positive measurement procedure is circular (all three seats).
2. `--tracked` (clean index: CI, `pre-push`) has no specified fingerprint or stand-in hit, so it
   checks almost nothing (s1, s2, s3).
3. `--sha256` subjects restricted to `SYNC/reviews/`, and `audit unavailable` refills not covered
   (s2, s3).
4. The hash is not re-checked at `vote`/`close` and this is not listed as a limit (s1, lone,
   confirmed).

Lone decisions recorded in round 3: s1 F8a (re-hash limit) confirmed major; s1 F13 (no
commit through the real hook) confirmed minor.

## Owner decision

Revision 4 applies exactly the four fixes above (N = 8 fixed, detection by a synthetic test,
false positives accepted by a count-only run against the operational database before the
implementation merges; full-text `item_path`/`fingerprint` in `--tracked`; any file under the
SYNC root for `--sha256`, with refills covered; re-hash limit stated). One verifier of a
different family from the author checks that the four are resolved. Then implementation starts.
