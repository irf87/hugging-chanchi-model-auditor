# S1 — risk-tiered flow (text only)

Role: agent-chanchi-executor. Worktree: the one you run from (branch `docs/risk-tiered-flow`).
Use the `CHANCHI_DB` and `CHANCHI_SYNC` already exported. Never read any `SYNC/` folder. Do not commit.
Read only the files named below. Do not change code or tests.

## The rule to write (owner decision, 2026-11-28)

The process scales with the risk of the change, to save tokens. The orchestrator picks the tier,
states it in the brief and the merge commit, and picks the higher tier when in doubt.

- **Low** (docs, wording, comments, test-only changes, small fixes outside critical areas):
  one executor at low effort and the gate; the orchestrator checks `git diff --stat` and the lines
  at risk. No audit.
- **Medium** (new or changed behavior in code, skills or agent roles): executor at medium effort,
  one auditor.
- **Critical** (security, privacy, secrets, data loss, migrations, irreversible or outward-facing
  actions): executor at medium effort, two auditors. A third auditor only when the human asks.

Token economy for every tier: briefs name the exact files and functions to touch; executors run
the targeted tests while working and the full gate once at the end; the orchestrator reads
`--stat` and targeted lines, not whole diffs.

## Edits

1. `AGENTS.md`, the bullet that starts "The author does not judge its own work" (lines ~116-124):
   rewrite it to state the three tiers and that the author never audits its own work. The file
   must stay ≤ 150 lines (it is 149 now), so the bullet must not grow by more than 1 line.
   Keep the "Procedure: `skill-chanchi-audit-rounds` ..." pointer.
2. `agents/agent-chanchi-orchestrator/AGENT.md`: item 4 (lines ~22-25) states the tiers and the
   token-economy line; the frontmatter `description` says "after the gate is green and, for medium
   and critical changes, an independent audit passed". Then run `uv run chanchi agents sync`.
3. `skills/skill-chanchi-audit-rounds/SKILL.md` line 8: say audits apply to medium (one seat) and
   critical (two seats) changes, and low changes are not audited.
4. `docs/designs/global-items.md`: one dated line "Revision (2026-11-28): ..." under the
   `## Redundant audits (cross-cutting)` heading, next to the 2026-11-27 line; do not rewrite history.

## Verify

`scripts/check` once at the end (last line). Report to the path below, first line
`STATUS: COMPLETE | STOPPED | BLOCKED`, then files changed and the check's last line. Keep the
report under 30 lines.
