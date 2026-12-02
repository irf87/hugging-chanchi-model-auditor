# Audit 30, round 1: consolidation

Subject: `feat/privacy-corpus-auto` at `ef47404`. Risk tier: critical, two seats.
Audits 25 and 29 on the same subject closed as `escalated` (`quorum`): harness quotas ran out
and a seat's report was lost with a scratch folder; both seats reran from scratch here.

| Seat | Auditor | Verdict | Open |
|---|---|---|---|
| 1 | opencode `hy4-flash-free` (tencent) | PASS WITH FIXES | 1 minor |
| 2 | cursor `grok-4.7` medium (xai) | PASS WITH FIXES | 2 minor |

Findings:
- F1 = D1 (both seats, minor): the design said every registered path locator is skipped; the code
  skips only registered projects that have scanned items. Fixed in the design.
- D2 (seat 2 only, minor): docs said any directory symlink clears `corpus_empty`; the code clears it
  only when the walk finds items. Dissent: confirmed (`privacy._corpus` checks `ref_items`). Fixed in
  the design and `FEATURE_MAP.md`.

Outcome: `accepted`; the minor fixes are applied without a new round.
