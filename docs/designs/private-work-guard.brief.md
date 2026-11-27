# Private-Work Guard — Brief

- **Author:** orchestrator (planning session, 2026-11-27)
- **Date:** 2026-11-27
- **Revision:** 1

## Request

Content derived from a consumer project's private work must not enter this public repository.
Today the only control is `tests/test_privacy.py`, which checks reference-project names and home
paths. Generic text derived from a private project therefore passes. Make the leak impossible by
default, and caught by a check when attempted.

The design covers five parts and nothing else:

1. **`chanchi privacy check`** — a CLI command with JSON output like every other command. It fails
   when the given text (default: the staged diff) (a) cites item paths of registered projects, found
   through `chanchi project items-dirs` and `chanchi items scan`; (b) uses stand-in names such as
   "Project A" or "Project B"; or (c) shares a long enough word sequence with the fingerprints of the
   items of registered projects. `scripts/check` runs it on the staged diff, and the pre-commit hook
   runs it too. A failure names the file, the rule and the fix ("move the content to `SYNC/`").
2. **Audits of documents in `SYNC/` without a repository commit.** `chanchi audit open` accepts a
   document identified by its content hash (`--sha256`), next to `--commit` and `--version`. Its
   reports default to `SYNC/reviews/<topic>/`.
3. **Default destination.** `skill-chanchi-audit-rounds`, `agent-chanchi-orchestrator` and the
   "Items and Other Projects" section of `AGENTS.md` state that work derived from a consumer project
   (inventories, role comparisons, standardization designs, global item drafts, migration plans and
   their audits) is written to `SYNC/` and run from a working directory outside this repository.
   Keep this text short: the check carries the invariant, the text only points to it.
4. **`tests/test_privacy.py`** is extended only where the CLI check cannot run (for example, review
   files that are not tracked yet).
5. **Tests** use synthetic registered projects only. No test, fixture, doc or commit may name a real
   consumer project, its paths or its items.

## Decisions taken by the orchestrator

These are decisions, not open questions. The executor may change one only with evidence, and must
say so in the design's "Decisions" section.

- **Fingerprints** are word n-grams (shingles) of the items of registered projects, after
  normalization (lowercase, collapsed whitespace, Markdown and frontmatter syntax stripped). The
  shingle length `N` and the match threshold are fixed by the design with a measurement: the
  design must show that the committed text of this repository produces **zero** false positives at
  the chosen `N` and threshold. Shared chanchi boilerplate (for example the item frontmatter and
  standard section names) is handled by an allowlist derived from this repository's own items, not
  by a lower threshold. The executor measures only on synthetic registered projects in the scratch
  database (items written for the measurement, including ones that reuse chanchi's own item
  boilerplate) and never reads a real registered project. The design also specifies a count-only
  run (`--counts-only`: number of findings per rule, no matched text, no paths outside this
  repository) that the orchestrator runs against the operational database before merge.
- **Scope of the scan:** the staged diff by default; `--path` and `--text -` (stdin) for ad hoc
  checks. Files under `SYNC/` are out of scope for the scan because they never enter the repository.
- **Hook and script:** the check is wired into `scripts/check` (staged diff) and the pre-commit hook.
  The pre-commit hook must never be bypassed with `--no-verify` (`AGENTS.md`).
- **Failure messages** name the file, the rule code and the fix. Exit code non-zero on any finding.
- **`audit open --sha256`:** the hash of the document's bytes is stored in the audit row, and the
  command refuses a document outside `SYNC/` when `--sha256` is used together with a commit-based
  subject, and refuses a path whose hash does not match.
- **Stand-in names:** a fixed list of patterns (`Project A`, `Project B`, `Proyecto A`, and similar
  placeholders) is enough; the design does not attempt semantic detection.

## Constraints

- Follow `AGENTS.md`. This session writes only the design document
  `docs/designs/private-work-guard.md` and, if needed, the design's review notes. It implements
  nothing: no code under `src/`, no tests, no edits to `AGENTS.md` or skills (those belong to
  later sessions).
- Read only this repository and public sources. Do not read `SYNC/`. Everything you need is in
  this brief and in the repository.
- Write the design in English. Talk to the owner in Spanish only through the orchestrator.
- Justify every part from chanchi code, chanchi designs (`docs/designs/`) or public sources. Each
  external source gets the "Adopt / Adapt / Avoid" section that `AGENTS.md` requires; if you use
  no external source, say so in that section.
- Use the scratch database for any CLI call: `CHANCHI_DB=<scratch>/S1.db` (chanchi creates it from the template on first use).
  Never write to the operational database.
- Do not commit. The orchestrator commits and audits.

## Required content of `docs/designs/private-work-guard.md`

1. Context and threat model (the leak path described above, in generic terms).
2. Design of each of the five parts, with the interfaces (command name, flags, JSON output shape,
   exit codes, failure message format).
3. The fingerprint method, with the chosen `N`, the threshold and the allowlist source, and the
   measurement that shows zero false positives on this repository's committed text.
4. Rejected alternatives, each with the reason.
5. Test plan using synthetic registered projects only, mapped to the exit signal below.
6. Decisions section (the decisions above, confirmed or changed with evidence).
7. Open questions, if any, each with a recommended answer. Do not leave a question open when the
   evidence settles it.

## Verification

- `uv run pytest` passes on the design branch (no code changed, so this is a baseline).
- `git diff --name-only main` lists only `docs/designs/private-work-guard.md` (and the brief,
  which the orchestrator commits first).
- Every command you cite in the design is run once in the scratch database and its output
  quoted in the report.

## Exit signal (for the whole change, to be checked by later sessions)

`scripts/check` green; a synthetic test proves `privacy check` rejects a staged file that quotes a
registered project's item, and accepts generic chanchi text; an audit of a document in `SYNC/` by
hash runs end to end on a scratch database.

## Report

Write your report to `<scratch>/S1-report.md`.
It must start with a status line `STATUS: COMPLETE | STOPPED | BLOCKED`, then: files changed,
verification commands with their output, decisions you changed (with evidence), choices the brief
left open that you had to make (list each one), and anything you ruled out.
Stop and report `STOPPED` if a required decision is a product or policy choice that the brief does
not settle; do not invent one.
