VERDICT: PASS WITH FIXES

## Findings

| id | severity | where | problem | evidence | fix |
|---|---|---|---|---|---|
| F1 | minor | `README.md:159`, `README.md:169`, `README.md:179`, `README.md:181` | The user-facing "Audits" section still describes the pre-change three-seat rule. It says "An audit has three auditors of different model families", shows `chanchi audit open ... --commit <sha>` with no `--seats`, says "A round with fewer than three distinct known families is recorded as degraded", and defines `accepted` as "at least two approvals". All four statements are false for the new default (`--seats 1`, degraded when distinct known families `< k`, accepted on one approval). This is outside the brief's decision 6 file list (AGENTS.md, skill, agent, global-items.md), so it does not fail the brief, but it is user-facing documentation left contradicted by the code. | `git grep -n -e "three auditors" -e "fewer than three distinct" -e "at least two approvals" 0afb57f -- README.md` -> lines 159/179/181 above; `src/chanchi/cli.py:934` sets `--seats` default `1`; `audits.py:151-158` (`is_degraded` compares families to stored seats) and `audits.py:807-826` (`outcome` uses `need = min(2, seats)`). The 1-seat e2e below closed `accepted` on a single approval. | Update the README "Audits" prose to the new rule (one auditor by default, two for a critical subject, three only on human request; degraded vs stored seat count; approval threshold `min(2, seats)`) and add `--seats` to the example. Not blocking; brief scope was satisfied. |

## Verification (all brief checks re-run locally, not trusted from claims)

Environment: branch `feat/audit-seat-count` at `0afb57f`; worktree clean; scratch `CHANCHI_DB`/`CHANCHI_SYNC` under my report dir only, no operational DB, no `SYNC/` read.

1. **Decisions 1-6, k=3 unchanged.** Diff `git diff main...0afb57f` reviewed in full (16 files). CLI `--seats` default 1 (`cli.py:934`), library default 3 (`audits.py:591`), `validate_choice("seats", ..., SEATS)` (`audits.py:602`). `audit round` has no `--seats` and reuses stored count via `next_round` (`audits.py:974`). `unavailable`/`vote`/`dissent` validate seat against `_seat_numbers(stored seats)` (`audits.py:667,715,772`), and `next_round` refills only seats in that range (`audits.py:974`). `outcome` keeps the old rule at k=3: `need=min(2,3)=2`, `blocking_dissent = 3>=2 and any(...)` (`audits.py:807-826`). Note: with the author's family known and in the roster, k=3 seat *ordering* now prefers non-author families first (measured: seats `[agy:google, opencode:minimax, claude:anthropic]`), a direct consequence of decision 5's author-family preference; the family set, `degraded` and all outcomes are unchanged, so this is not a regression.

2. **Outcome branches and dissent.** `tests/test_audits.py::test_outcome_for_one_and_two_seats` parametrizes quorum, rework, accepted, fix, round_cap and confirmed/rejected dissent for both k=1 and k=2. `dissent()` refuses k<2 with `field="seat"` and the "next round brief" hint (`audits.py:773-779`); `outcome()` ignores dissent at k=1. All pass.

3. **Migration 007 + template.db.** `007_audit_seat_count.sql` = `ALTER TABLE audits ADD COLUMN seats INTEGER NOT NULL DEFAULT 3`. `template.db` `audits` table has `seats INTEGER NOT NULL DEFAULT 3` and `PRAGMA user_version = 7`; migrations 001..007 present with no gaps. Applied migration 007 to a real v6 template from main: applied `[7]`, `user_version` 7, column `('seats','INTEGER','3')`, and a pre-existing audit row retained `seats=3`. `chanchi db status`: template pending 0.

4. **Tests and gate.** `uv run pytest -q` -> `1105 passed`. `bash scripts/check` -> `All checks passed!` (privacy counts `item_path 0`, `stand_in_name 0`, `fingerprint 0`; `corpus_empty` warning only). `uv run pytest -q tests/test_privacy.py` -> 6 passed.

5. **Rule text.** `AGENTS.md` 149 lines (<=150), and AGENTS.md:116-124, skill steps 1/2/6/7 (`SKILL.md:14,16-25,39-41,43-50`), `agents/agent-chanchi-orchestrator/AGENT.md:20-23`, and `docs/designs/global-items.md:28-32,391-393` all state the one/two/three rule, `min(2, seats)` acceptance, author-family preference and the k>=2 dissent limit, consistent with the code. Wrappers regenerated and committed: `.agents/agents/agent-chanchi-orchestrator/agent.md`, `.claude/agents/agent-chanchi-orchestrator.md`, `.cursor/agents/agent-chanchi-orchestrator.md`, `.opencode/agents/agent-chanchi-orchestrator.md` each carry the new text. global-items.md keeps the original rule as history (Revision note), per the brief.

6. **Privacy.** Added lines in the diff contain no home path or real user project name. Only `<scratch>` occurrence in changed files is the literal rule text in `AGENTS.md:146`, not a real path. F1 above is the sole documentation drift.

7. **End-to-end k=1 (exit signal).** On a fresh scratch DB with seeded roster models and families: `chanchi audit open --kind design ... --author claude:opus:high --commit abc123` (no `--seats`) -> `seats: [agy:gemini-4-neon-high:high]` (non-author family), `degraded: false`, `outcome: null`; `audit vote 1 --round 1 --seat 1 --verdict pass --minor 1`; `audit close 1 --round 1` -> `outcome: accepted`, `audit_closed_at` set, minor_fixes present; `audit show 1` -> `audit.seats: 1`. Also verified `audit open --seats 0/4` returns `invalid_value`/`field: seats`/`valid_values [1,2,3]` (tests), and `unavailable`/`vote` refuse seat 2 on a 1-seat audit.

## Open findings by severity

- blocking: 0
- major: 0
- minor: 1 (F1)
