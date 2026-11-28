# Audit 22 — implementation rounds 2 and 3

Subject: `feat/private-work-guard`. Owner rule for this audit: critical change, two verifiers
(seat 1 claude:sonnet:medium, anthropic; seat 3 cursor:grok-4.7-high-fast, xai). Seat 2 was not
launched and was recorded unavailable until the roster was exhausted.

| Round | Commit | Votes (s1 / s3) | Open blocking / major | Outcome |
|---|---|---|---|---|
| 1 | 76a5d4d | fail / fail (s2 pass_with_fixes) | 12 consolidated (C1–C12) | rework |
| 2 | f17f463 | fail / pass | 1 / 0 (N1) | fix |
| 3 | e2513e9 | pass / pass | 0 / 0 | accepted |

Round 1 lone-finding decisions are in `impl-round1-consolidation.md` (Lone decisions); the round was
closed before they were recorded in chanchi. Round 1 scope for rework: C1–C6. C7–C12 are deferred.

Round 2 lone decisions (recorded in chanchi):

- s1 N1, blocking, confirmed. A staged type change (`T`) produced two patch sections for one raw
  entry; the positional pairing then returned an empty added-line map for every file. Orchestrator
  repro: `T link.md` plus `A other.md` holding a stand-in gave `ok: true`, all counts 0. Fixed in
  `e2513e9`: `T` owns two sections, and any mismatch scans every file's full post-image.
- s1 N2, minor, confirmed and deferred: `str.splitlines` splits on form feed and other separators,
  shifting line numbers. Pre-existing; the fingerprint still fires.

Deferred follow-ups: C7–C12, N2, and the theoretical misalignment when section counts match by
coincidence (round 3 seat 1).
