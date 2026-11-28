# Audit seat count — brief

## Request

The owner rule (2026-11-27): audits of orchestrator work use **one auditor by default**, **two for
critical subjects**, and **a third only when the human asks**. Today `AGENTS.md`,
`skill-chanchi-audit-rounds`, `agents/agent-chanchi-orchestrator/AGENT.md`,
`docs/designs/global-items.md` and `chanchi audit open` require three seats. Using fewer today means
marking the unused seat unavailable until the roster is exhausted (five calls per round), and the
round is then flagged `degraded`.

## Decisions

1. **CLI.** `chanchi audit open --seats {1,2,3}`, default `1`. The count is stored on the audit
   (new migration `007_*.sql` plus regenerated `src/chanchi/data/template.db`, per `README.md`).
   `chanchi audit round` reuses the stored count; `chanchi audit unavailable` refills only seats
   inside that count. Existing audits keep three seats (migration default `3`).
2. **Critical subjects** take `--seats 2`: security, privacy, secrets, data loss, database
   migrations, and irreversible or outward-facing actions. The orchestrator chooses; a third seat
   (`--seats 3`) only when the human asks.
3. **Outcome** for `k` seats (`k` = stored count), checked in order:
   - fewer than `min(2, k)` voted seats → `escalated` (`quorum`);
   - fails `>= min(2, k)` → `rework`;
   - approvals `>= min(2, k)` and no confirmed lone blocking/major dissent → `accepted`;
   - otherwise `fix`; round 3 ending in `fix`/`rework` → `escalated` (`round_cap`).
   `k = 3` must behave exactly as today (existing tests unchanged).
4. **Lone findings.** Dissent records apply only when `k >= 2`. With one seat the orchestrator fixes
   or rejects each finding in the next round brief.
5. **Degraded** means fewer distinct known families than `k` among the seats (unchanged meaning for
   `k = 3`). Prefer a seat family different from the author's model family when the roster allows.
6. **Text.** Replace "three auditors per round … two of three" in `AGENTS.md` (stay ≤ 150 lines),
   the skill (procedure steps 1, 2, 6, 7), the orchestrator agent (regenerate wrappers with
   `uv run chanchi agents sync`) and `docs/designs/global-items.md` (the redundant-audit rule;
   mark it as a Revision note, do not rewrite history) with the rule above. Keep each line short.

## Exit signal

`uv run pytest` and `scripts/check` pass; new tests cover `k = 1` and `k = 2` for every outcome
branch, `--seats` validation, `audit round` reuse, and `unavailable` not refilling beyond `k`; an
end-to-end run on a scratch database opens a 1-seat audit, votes pass and closes `accepted`.
