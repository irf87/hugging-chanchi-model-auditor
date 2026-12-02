VERDICT: PASS

Audit 31, round 1 — subject `fix/cursor-cli-update` @ `002fd07`, diff `main...002fd07`. Worktree clean; no write to subject. Scratch `CHANCHI_DB`/`CHANCHI_SYNC` used for all commands. `agent --help` read only (no session started).

| id | severity | where | problem | evidence | fix |
|----|----------|-------|---------|----------|-----|
| F1 | minor | `docs/superpowers/plans/2026-11-23-cursor-harness.md` (lines 70, 115, 151, 173, 206, 216, 220) | A file outside the brief's literal exception list still contains `--trust --force` launch-line instructions. | File is dated 2026-11-23, `Status: Accepted` — an archived plan of the original cursor-harness change, i.e. it "records the past" (the brief's stated rationale for its exceptions). It is not active guidance; no tracked source or current doc tells an agent to use `--trust --force` except the two excepted patterns (`docs/designs/cursor-harness*`, `docs/designs/reviews/`). `AGENTS.md:137` mentions it only as "replacement for `--trust --force`", not as an instruction. | No change required if treated as a past record per the rationale; otherwise add this path to the exception set. Non-blocking. |

Findings by check:
1. PASS — `harnesses.py:113-123` cursor branch emits `agent -p --permission-mode bypassPermissions --model <m>[ --reasoning-effort <e>] -- "<role>" < /dev/null`; no `--trust`, `--force` or `--add-dir`; model verbatim and `_dq` role quoting unchanged; other harness branches untouched in the diff. `agent --help` confirms `--permission-mode` (incl. `bypassPermissions`) and `--reasoning-effort` (alias `--effort`); no `--trust`/`--force`. Note: `--add-dir` still appears in help but is refused at session start per the brief, so ignoring it is correct.
2. PASS — `test_harnesses.py` and `test_audits.py` assert with-effort, no-effort, and `add_dirs`-given cases, and assert absence of `--add-dir`; with_effort in test_audits checks `--reasoning-effort medium` and the `cursor:gpt-5.4-high:medium` spec.
3. PASS — `AGENTS.md`, `README.md`, both SKILL.md files match the code. `AGENTS.md` = 149 lines (<=150); SKILL budgets pass. Historical `--trust --force` text is confined to the two excepted patterns plus F1 (archived plan).

Test evidence: `CHANCHI_DB=<report>/scratch.db CHANCHI_SYNC=<report>/sync uv run pytest -q tests/test_harnesses.py tests/test_audits.py tests/test_rules_budget.py` → 128 passed in 1.69s.

Open counts: 0 blocking, 0 major, 1 minor (F1, non-blocking/likely acceptable as a past record). No earlier round findings to re-check.

---
Orchestrator decision on F1: no change. `docs/superpowers/plans/` holds accepted plans that record
the past, like `docs/designs/cursor-harness*`; outcome `accepted`.
