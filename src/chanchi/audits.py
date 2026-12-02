"""Redundant audits: open an audit, seat one to three auditors, show it.

Design: docs/designs/global-items.md, "Redundant audits". This module opens audits and rounds,
fills seats from the roster, refills a seat whose auditor could not run, and reads audits back.
chanchi never launches a harness: `launch` is a line for the orchestrator to run.

A `--sha256` subject is a regular file under SYNC (docs/designs/private-work-guard.md, Part 2).
The round stores `sha256:<hex>`. Seat launch lines name that file and add the sync root.
"""

from __future__ import annotations

import hashlib
import re
import shutil
import sqlite3
from collections.abc import Callable
from pathlib import Path

from chanchi import harnesses, items, modelspec, projects, taxonomy
from chanchi.db import transaction
from chanchi.errors import ChanchiError
from chanchi.timeutil import utc_now

SEATS = (1, 2, 3)
AUDITOR_AGENT = "agent-chanchi-auditor"
PROMPT = "<prompt>"
REPORT_DIR = "<report-dir>"
MIN_VOTERS = 2
MAX_ROUNDS = 3
_SHA256_HEX = re.compile(r"^[0-9a-f]{64}$")
_HASH_SUBJECT = re.compile(r"^sha256:[0-9a-f]{64}$")
_NO_SHA256_KINDS = frozenset({"item", "adoption"})

Which = Callable[[str], str | None]


def _text(field: str, value: str | None) -> str:
    text = (value or "").strip()
    if not text:
        raise ChanchiError("invalid_value", f"{field} must not be empty", field=field)
    return text


def _spec(agent: str, model: str, effort: str | None) -> str:
    return modelspec.format_spec(agent, model, effort)


def _audit_row(conn: sqlite3.Connection, audit_id: int) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM audits WHERE id = ?", (audit_id,)).fetchone()
    if row is None:
        raise ChanchiError(
            "unknown_audit",
            f"audit {audit_id} does not exist",
            field="audit",
            hint="run `chanchi audit list` to see the audits",
        )
    return row


# --- project and change (decision D5) ---------------------------------------


def resolve_project_id(conn: sqlite3.Connection, slug: str | None) -> int | None:
    """An explicit slug must exist; without one, the project detected from git when it has a row, else None."""
    if slug is not None:
        return projects.resolve_project(conn, slug)["id"]
    try:
        detected, _ = projects.identify(None, conn=conn)
    except ChanchiError:
        return None
    row = conn.execute("SELECT id FROM projects WHERE slug = ?", (detected,)).fetchone()
    return row["id"] if row is not None else None


def _change_id(conn: sqlite3.Connection, project_id: int | None, ref: str) -> int:
    ref = _text("change", ref)
    if project_id is None:
        raise ChanchiError(
            "missing_prerequisite",
            "--change needs a project and none was found",
            field="change",
            hint="pass --project <slug> (a project is created by `chanchi change open` or `chanchi project register`)",
        )
    row = conn.execute(
        "SELECT id FROM changes WHERE project_id = ? AND ref = ?", (project_id, ref)
    ).fetchone()
    if row is None:
        known = [
            r["ref"] for r in conn.execute("SELECT ref FROM changes WHERE project_id = ? ORDER BY ref", (project_id,))
        ]
        raise ChanchiError(
            "unknown_change",
            f"change {ref!r} does not exist in this project",
            field="change",
            valid_values=known,
            hint="open it with `chanchi change open`",
        )
    return row["id"]


def _need(seats: int) -> int:
    """Votes required to decide: one when the audit has one seat, otherwise two."""
    return min(MIN_VOTERS, seats)


def _seat_numbers(seats: int) -> tuple[int, ...]:
    return SEATS[:seats]


def _author_family(conn: sqlite3.Connection, author_model_id: int | None) -> str | None:
    if author_model_id is None:
        return None
    row = conn.execute(
        """
        SELECT CASE WHEN m.alias_of_model_id IS NOT NULL THEN cm.family ELSE m.family END AS family
        FROM models m
        LEFT JOIN models cm ON cm.id = m.alias_of_model_id
        WHERE m.id = ?
        """,
        (author_model_id,),
    ).fetchone()
    return row["family"] if row else None


def _author_model_id(conn: sqlite3.Connection, author: str) -> int | None:
    """The catalog row of the author's spec, or None (decision D6: never an error)."""
    try:
        parsed = modelspec.parse(author, field="author")
    except ChanchiError:
        return None
    row = conn.execute(
        """
        SELECT COALESCE(cm.id, m.id) AS id
        FROM models m
        LEFT JOIN models cm ON cm.id = m.alias_of_model_id
        WHERE m.agent = ? AND m.model = ?
          AND (m.active = 1 OR (m.alias_of_model_id IS NOT NULL AND cm.active = 1))
        """,
        (parsed.agent, parsed.model),
    ).fetchone()
    return row["id"] if row is not None else None


# --- seats -------------------------------------------------------------------


def _active_seats(conn: sqlite3.Connection, round_id: int) -> list[sqlite3.Row]:
    return conn.execute(
        """
        SELECT s.*, m.agent, m.model, m.active,
               CASE WHEN m.alias_of_model_id IS NOT NULL THEN cm.family ELSE m.family END AS family,
               COALESCE(cm.id, m.id) AS canonical_model_id,
               COALESCE(cm.agent, m.agent) AS canonical_agent,
               COALESCE(cm.model, m.model) AS canonical_model,
               COALESCE(cm.active, m.active) AS canonical_active,
               COALESCE(s.effort, m.alias_effort) AS canonical_effort
        FROM audit_seats s
        JOIN models m ON m.id = s.model_id
        LEFT JOIN models cm ON cm.id = m.alias_of_model_id
        WHERE s.round_id = ? AND s.status != 'unavailable'
        ORDER BY s.seat
        """,
        (round_id,),
    ).fetchall()


def _unavailable_specs(conn: sqlite3.Connection, audit_id: int) -> set[str]:
    rows = conn.execute(
        """
        SELECT m.agent, m.model, s.effort,
               COALESCE(cm.agent, m.agent) AS canonical_agent,
               COALESCE(cm.model, m.model) AS canonical_model,
               COALESCE(s.effort, m.alias_effort) AS canonical_effort
        FROM audit_seats s
        JOIN audit_rounds r ON r.id = s.round_id
        JOIN models m ON m.id = s.model_id
        LEFT JOIN models cm ON cm.id = m.alias_of_model_id
        WHERE r.audit_id = ? AND s.status = 'unavailable'
        """,
        (audit_id,),
    ).fetchall()
    blocked: set[str] = set()
    for r in rows:
        blocked.add(_spec(r["agent"], r["model"], r["effort"]))
        if r["canonical_agent"] != r["agent"] or r["canonical_model"] != r["model"]:
            blocked.add(_spec(r["canonical_agent"], r["canonical_model"], r["canonical_effort"]))
    return blocked


def is_degraded(conn: sqlite3.Connection, round_id: int) -> bool:
    """Fewer distinct known families than the audit's seat count, among seats that are not unavailable."""
    families = {row["family"] for row in _active_seats(conn, round_id) if row["family"]}
    row = conn.execute(
        "SELECT a.seats FROM audits a JOIN audit_rounds r ON r.audit_id = a.id WHERE r.id = ?",
        (round_id,),
    ).fetchone()
    return len(families) < int(row["seats"])


def refresh_degraded(conn: sqlite3.Connection, round_id: int) -> bool:
    degraded = is_degraded(conn, round_id)
    conn.execute("UPDATE audit_rounds SET degraded = ? WHERE id = ?", (int(degraded), round_id))
    return degraded


def _family_hint(agent: str, model: str) -> str:
    return f"chanchi models set {agent}:{model} --family <name>"


def _candidates(
    conn: sqlite3.Connection, roster: list[dict], taken: set[str], blocked: set[str], which: Which
) -> tuple[list[dict], list[dict]]:
    """Split the roster into usable entries (in order) and skipped ones with their reason."""
    usable: list[dict] = []
    skipped: list[dict] = []
    seen: set[str] = set()
    for entry in roster:
        harness, model, effort = entry["harness"], entry["model"], entry.get("effort")
        spec = _spec(harness, model, effort)
        skip: dict | None = None
        row = conn.execute("SELECT * FROM models WHERE agent = ? AND model = ?", (harness, model)).fetchone()
        if not harnesses.available(harness, which):
            binary = harnesses.binary(harness)
            target = harness if binary == harness else f"{binary} ({harness})"
            skip = {"reason": "not_on_path", "hint": f"install {target} or put it on PATH"}
        elif row is None:
            skip = {
                "reason": "not_in_catalog",
                "hint": f"chanchi models add --agent {harness} --model {model} --cost <1-3>",
            }
        elif not row["active"]:
            if row["alias_of_model_id"] is not None:
                canon = conn.execute(
                    "SELECT agent, model FROM models WHERE id = ?", (row["alias_of_model_id"],)
                ).fetchone()
                hint_spec = modelspec.format_spec(canon["agent"], canon["model"], row["alias_effort"])
                skip = {"reason": "inactive", "hint": f"use {hint_spec} instead"}
            else:
                skip = {"reason": "inactive", "hint": f"chanchi models set {harness}:{model} --active 1"}
        elif spec in blocked:
            skip = {"reason": "unavailable", "hint": "this auditor was marked unavailable in this audit"}
        elif spec in taken or spec in seen:
            skip = {"reason": "already_seated", "hint": "one spec never holds two seats of a round"}
        if skip is not None:
            item = {"spec": spec, **skip}
            if row is not None and row["family"] is None:
                item["family_hint"] = _family_hint(harness, model)
            skipped.append(item)
            continue
        seen.add(spec)
        usable.append({"entry": entry, "spec": spec, "row": row})
    return usable, skipped


def _fill(
    conn: sqlite3.Connection,
    round_id: int,
    seat_numbers: list[int],
    roster: list[dict],
    *,
    audit_id: int,
    which: Which = shutil.which,
    now: str | None = None,
    prompt: str = PROMPT,
    add_dirs: tuple[str, ...] = (REPORT_DIR,),
    avoid_family: str | None = None,
) -> tuple[list[dict], list[dict]]:
    """Seat the given numbers from the roster, preferring families not yet seated.

    Known families other than the author's come first, then the author's family, then the rest
    in roster order. Returns (seated, skipped); fewer seats than asked means the roster is
    exhausted. The caller holds the transaction.
    """
    existing = _active_seats(conn, round_id)
    taken: set[str] = set()
    for r in existing:
        taken.add(_spec(r["agent"], r["model"], r["effort"]))
        canon_spec = _spec(r["canonical_agent"], r["canonical_model"], r["canonical_effort"])
        stored_spec = _spec(r["agent"], r["model"], r["effort"])
        if canon_spec != stored_spec:
            taken.add(canon_spec)
    blocked = _unavailable_specs(conn, audit_id)
    usable, skipped = _candidates(conn, roster, taken, blocked, which)
    families = {r["family"] for r in existing if r["family"]}
    chosen: list[dict] = []

    def take(want_known: bool, skip_author: bool) -> None:
        for cand in usable:
            if len(chosen) >= len(seat_numbers) or cand in chosen:
                continue
            family = cand["row"]["family"]
            if want_known and (not family or family in families):
                continue
            if skip_author and family == avoid_family:
                continue
            chosen.append(cand)
            if family:
                families.add(family)

    take(True, True)
    take(True, False)
    take(False, False)
    stamp = now or utc_now()
    seated: list[dict] = []
    for seat, cand in zip(seat_numbers, chosen):
        entry, row = cand["entry"], cand["row"]
        launch = harnesses.launch(
            entry["harness"],
            agent=AUDITOR_AGENT,
            model=entry["model"],
            effort=entry.get("effort"),
            prompt=prompt,
            profile="read-only",
            add_dirs=add_dirs,
        )
        conn.execute(
            "INSERT INTO audit_seats (round_id, seat, model_id, effort, status, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, 'assigned', ?, ?)",
            (round_id, seat, row["id"], entry.get("effort"), stamp, stamp),
        )
        view = {
            "seat": seat,
            "spec": cand["spec"],
            "family": row["family"],
            "effort": entry.get("effort"),
            "status": "assigned",
            "launch": launch,
        }
        if row["family"] is None:
            view["hint"] = _family_hint(entry["harness"], entry["model"])
        seated.append(view)
    return seated, skipped


def _seat_view(
    row: sqlite3.Row,
    *,
    launch: bool,
    prompt: str = PROMPT,
    add_dirs: tuple[str, ...] = (REPORT_DIR,),
) -> dict:
    view = {
        "seat": row["seat"],
        "spec": _spec(row["agent"], row["model"], row["effort"]),
        "family": row["family"],
        "effort": row["effort"],
        "status": row["status"],
        "launch": None,
    }
    if launch and row["status"] == "assigned":
        view["launch"] = harnesses.launch(
            row["agent"],
            agent=AUDITOR_AGENT,
            model=row["model"],
            effort=row["effort"],
            prompt=prompt,
            profile="read-only",
            add_dirs=add_dirs,
        )
    if row["family"] is None:
        view["hint"] = _family_hint(row["agent"], row["model"])
    return view


# --- helpers -----------------------------------------------------------------


def _subject_at(commit: str | None, version: str | None) -> str:
    if (commit is None) == (version is None):
        raise ChanchiError(
            "invalid_value",
            "pass exactly one of --commit and --version",
            field="commit",
            hint="--commit <sha> for a repository subject, --version <x.y.z> for an item",
        )
    return _text("commit" if commit is not None else "version", commit if commit is not None else version)


def _round_subject(
    kind: str, ref: str, commit: str | None, version: str | None, sync_root: Path | None
) -> str:
    """`subject_at` of a round: `<version>@<content hash>` for an item (decision D6), else commit or version."""
    if kind != "item":
        return _subject_at(commit, version)
    if commit is not None:
        raise ChanchiError(
            "invalid_value",
            "an item audit takes --version, not --commit",
            field="commit",
            hint="--version <x.y.z> of the item; chanchi records the content hash",
        )
    if version is None:
        raise ChanchiError(
            "invalid_value", "an item audit needs --version <x.y.z>", field="version",
            hint="the item's current version: `chanchi items list`",
        )
    return items.subject_at(sync_root, ref, _text("version", version))


def _round_row(conn: sqlite3.Connection, audit_id: int, round_no: int) -> sqlite3.Row:
    rnd = conn.execute(
        "SELECT * FROM audit_rounds WHERE audit_id = ? AND round = ?", (audit_id, round_no)
    ).fetchone()
    if rnd is None:
        known = [
            r["round"]
            for r in conn.execute(
                "SELECT round FROM audit_rounds WHERE audit_id = ? ORDER BY round", (audit_id,)
            )
        ]
        raise ChanchiError(
            "invalid_value", f"audit {audit_id} has no round {round_no}", field="round", valid_values=known
        )
    return rnd


def _open_round(conn: sqlite3.Connection, audit_id: int, round_no: int) -> sqlite3.Row:
    rnd = _round_row(conn, audit_id, round_no)
    if rnd["closed_at"] is not None:
        raise ChanchiError(
            "invalid_transition",
            f"round {round_no} of audit {audit_id} is closed",
            field="round",
            hint="open the next round with `chanchi audit round`, or ask the human when it is escalated",
        )
    return rnd


def _require_seat(
    conn: sqlite3.Connection, round_id: int, round_no: int, seat: int, *, status: str, action: str
) -> sqlite3.Row:
    current = next((r for r in _active_seats(conn, round_id) if r["seat"] == seat), None)
    if current is None:
        raise ChanchiError(
            "invalid_transition",
            f"seat {seat} of round {round_no} is empty",
            field="seat",
            hint="the roster had no auditor left for it",
        )
    if current["status"] != status:
        article = "an" if status == "assigned" else "a"
        raise ChanchiError(
            "invalid_transition",
            f"seat {seat} is {current['status']}, only {article} {status} seat can {action}",
            field="seat",
        )
    return current


def _finalize_round_open(
    conn: sqlite3.Connection,
    audit_id: int,
    round_no: int,
    round_id: int,
    skipped: list[dict],
    stamp: str,
    *,
    prompt: str = PROMPT,
    add_dirs: tuple[str, ...] = (REPORT_DIR,),
) -> dict:
    """Recompute degraded, apply the quorum escalation rule, and return the round-open payload."""
    degraded = refresh_degraded(conn, round_id)
    active = _active_seats(conn, round_id)
    stored = conn.execute("SELECT seats FROM audits WHERE id = ?", (audit_id,)).fetchone()
    outcome_val = escalation = None
    if len(active) < _need(int(stored["seats"])):
        outcome_val, escalation = "escalated", "quorum"
        conn.execute(
            "UPDATE audit_rounds SET outcome = ?, escalation = ?, closed_at = ? WHERE id = ?",
            (outcome_val, escalation, stamp, round_id),
        )
        conn.execute(
            "UPDATE audits SET outcome = ?, closed_at = ? WHERE id = ?", (outcome_val, stamp, audit_id)
        )
    seats = [
        _seat_view(r, launch=outcome_val is None, prompt=prompt, add_dirs=add_dirs) for r in active
    ]
    return {
        "audit_id": audit_id,
        "round": round_no,
        "degraded": degraded,
        "outcome": outcome_val,
        "escalation": escalation,
        "skipped": skipped,
        "seats": seats,
    }


def _non_negative(field: str, value: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ChanchiError("invalid_value", f"{field} must be a non-negative integer, got {value!r}", field=field)
    return value


def _field(row, key: str, default=None):
    try:
        val = row[key]
    except (KeyError, IndexError):
        return default
    return default if val is None else val


def _is_approval(vote_row) -> bool:
    verdict = _field(vote_row, "verdict")
    if verdict == "pass":
        return True
    if verdict == "pass_with_fixes":
        return _field(vote_row, "blocking", 0) == 0 and _field(vote_row, "major", 0) == 0
    return False


def _require_sync(sync_root: Path | None) -> Path:
    if sync_root is None or not sync_root.is_dir():
        raise ChanchiError(
            "missing_prerequisite",
            "SYNC is not initialized",
            field="sync",
            hint="chanchi sync init",
        )
    return sync_root


def _review_topic(ref: str) -> str:
    """`<topic>` from `reviews/<topic>/...` in the ref, else the filename stem.

    A file named `name.brief.md` drops `.brief` before `.md`.
    """
    parts = Path(ref).parts
    if "reviews" in parts:
        index = parts.index("reviews")
        if index + 1 < len(parts) - 1:
            return parts[index + 1]
    name = Path(ref).name
    if name.endswith(".brief.md"):
        return name[: -len(".brief.md")]
    return Path(name).stem


def _report_dir(sync_root: Path, ref: str) -> str:
    return f"{sync_root}/reviews/{_review_topic(ref)}/"


def _contained_file(sync_root: Path, ref: str) -> Path:
    """A regular file under `sync_root`, or `invalid_value` on `ref`.

    `sync_root` itself may be a symlink (SYNC often is). Components of `ref` may not:
    a symlink inside SYNC is rejected, and the resolved path must stay under the
    resolved sync root.
    """
    path = Path(ref)
    if path.is_absolute() or ".." in path.parts:
        raise ChanchiError(
            "invalid_value",
            "ref must be a relative path under SYNC with no .. segments",
            field="ref",
            hint="a path relative to the SYNC root, for example ITEMS/skills/name.md",
        )
    current = sync_root
    for part in path.parts:
        if part in ("", "."):
            continue
        current = current / part
        if current.is_symlink():
            raise ChanchiError(
                "invalid_value",
                "ref must not traverse a symlink inside SYNC",
                field="ref",
                hint="pass the real file path under SYNC",
            )
    candidate = (sync_root / path).resolve()
    root = sync_root.resolve()
    if not candidate.is_file():
        raise ChanchiError(
            "invalid_value",
            "ref must be a regular file under SYNC",
            field="ref",
            hint="pass a relative path to a file that exists in SYNC",
        )
    try:
        candidate.relative_to(root)
    except ValueError:
        raise ChanchiError(
            "invalid_value",
            "ref resolves outside SYNC",
            field="ref",
            hint="pass a path that stays inside the SYNC root",
        ) from None
    return candidate


def _hash_subject(ref: str, sha256: str, sync_root: Path | None) -> str:
    """`sha256:<hex>` after the file under SYNC matches `sha256`."""
    root = _require_sync(sync_root)
    digest = (sha256 or "").strip()
    if _SHA256_HEX.fullmatch(digest) is None:
        raise ChanchiError(
            "invalid_value",
            "sha256 must be 64 lowercase hex characters",
            field="sha256",
            hint="the SHA-256 of the file bytes, as `shasum -a 256` prints in its first field",
        )
    candidate = _contained_file(root, ref)
    actual = hashlib.sha256(candidate.read_bytes()).hexdigest()
    if actual != digest:
        raise ChanchiError(
            "invalid_value",
            "sha256 does not match the file",
            field="sha256",
            hint="recompute with `shasum -a 256` on the file under SYNC and pass the first field",
        )
    return f"sha256:{digest}"


def _launch_binding(subject_at: str, ref: str, sync_root: Path | None) -> tuple[str, tuple[str, ...], str | None]:
    """Prompt, add_dirs and report_dir for a round. Hash subjects name the file and the sync root."""
    if _HASH_SUBJECT.fullmatch(subject_at or "") is None:
        return PROMPT, (REPORT_DIR,), None
    root = _require_sync(sync_root)
    prompt = f"{subject_at} {ref} {PROMPT}"
    return prompt, (REPORT_DIR, str(root)), _report_dir(root, ref)


def _with_report_dir(payload: dict, report_dir: str | None) -> dict:
    if report_dir is not None:
        payload["report_dir"] = report_dir
    return payload


# --- open --------------------------------------------------------------------


def open_audit(
    conn: sqlite3.Connection,
    *,
    kind: str,
    ref: str,
    author: str,
    commit: str | None = None,
    version: str | None = None,
    sha256: str | None = None,
    change: str | None = None,
    project_id: int | None = None,
    seats: int = 3,
    roster: list[dict],
    which: Which = shutil.which,
    now: str | None = None,
    sync_root: Path | None = None,
) -> dict:
    """Create an audit and its round 1, then fill `seats` auditors from the roster.

    The library default is 3 so existing callers keep the previous count. The CLI default is 1.
    """
    taxonomy.validate_choice("kind", kind, taxonomy.AUDIT_SUBJECT_KINDS)
    taxonomy.validate_choice("seats", seats, SEATS)
    ref = _text("ref", ref)
    author = _text("author", author)
    if sha256 is not None:
        if commit is not None or version is not None:
            raise ChanchiError(
                "invalid_value",
                "pass exactly one of --commit, --version and --sha256",
                field="sha256",
                hint="--sha256 hashes a file under SYNC and cannot be combined with --commit or --version",
            )
        if kind in _NO_SHA256_KINDS:
            raise ChanchiError(
                "invalid_value",
                "an item or adoption audit does not take --sha256",
                field="sha256",
                hint="use --version for an item and --commit for an adoption",
            )
        subject_at = _hash_subject(ref, sha256, sync_root)
    else:
        subject_at = _round_subject(kind, ref, commit, version, sync_root)
    prompt, add_dirs, report_dir = _launch_binding(subject_at, ref, sync_root)
    stamp = now or utc_now()
    with transaction(conn):
        change_id = _change_id(conn, project_id, change) if change is not None else None
        author_id = _author_model_id(conn, author)
        audit_id = conn.execute(
            "INSERT INTO audits (subject_kind, subject_ref, project_id, change_id, author_raw, "
            "author_model_id, seats, opened_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (kind, ref, project_id, change_id, author, author_id, seats, stamp),
        ).lastrowid
        round_id = conn.execute(
            "INSERT INTO audit_rounds (audit_id, round, subject_at, opened_at) VALUES (?, 1, ?, ?)",
            (audit_id, subject_at, stamp),
        ).lastrowid
        _, skipped = _fill(
            conn, round_id, list(_seat_numbers(seats)), roster, audit_id=audit_id, which=which,
            now=stamp, prompt=prompt, add_dirs=add_dirs, avoid_family=_author_family(conn, author_id),
        )
        return _with_report_dir(
            _finalize_round_open(
                conn, audit_id, 1, round_id, skipped, stamp, prompt=prompt, add_dirs=add_dirs,
            ),
            report_dir,
        )


# --- unavailable ---------------------------------------------------------------


def mark_unavailable(
    conn: sqlite3.Connection,
    audit_id: int,
    *,
    round: int,  # noqa: A002 - the CLI flag is --round
    seat: int,
    reason: str,
    roster: list[dict],
    which: Which = shutil.which,
    now: str | None = None,
    sync_root: Path | None = None,
) -> dict:
    """Record that a seat's auditor could not run and refill the seat from the roster."""
    audit = _audit_row(conn, audit_id)
    reason = _text("reason", reason)
    taxonomy.validate_choice("seat", seat, _seat_numbers(int(audit["seats"])))
    stamp = now or utc_now()
    with transaction(conn):
        rnd = _open_round(conn, audit_id, round)
        prompt, add_dirs, _ = _launch_binding(rnd["subject_at"], audit["subject_ref"], sync_root)
        current = _require_seat(conn, rnd["id"], round, seat, status="assigned", action="become unavailable")
        conn.execute(
            "UPDATE audit_seats SET status = 'unavailable', reason = ?, updated_at = ? WHERE id = ?",
            (reason, stamp, current["id"]),
        )
        seated, skipped = _fill(
            conn, rnd["id"], [seat], roster, audit_id=audit_id, which=which, now=stamp,
            prompt=prompt, add_dirs=add_dirs,
            avoid_family=_author_family(conn, audit["author_model_id"]),
        )
        degraded = refresh_degraded(conn, rnd["id"])
    return {
        "audit_id": audit_id,
        "round": round,
        "unavailable": {
            "seat": seat,
            "spec": _spec(current["agent"], current["model"], current["effort"]),
            "reason": reason,
        },
        "seat": seated[0] if seated else None,
        "degraded": degraded,
        "skipped": skipped,
    }


# --- vote, dissent, outcome, close, round ------------------------------------


def vote(
    conn: sqlite3.Connection,
    audit_id: int,
    *,
    round: int,  # noqa: A002 - the CLI flag is --round
    seat: int,
    verdict: str,
    blocking: int,
    major: int,
    minor: int,
    report: str,
    now: str | None = None,
) -> dict:
    """Record an auditor seat's verdict, severity counts and report path."""
    audit = _audit_row(conn, audit_id)
    taxonomy.validate_choice("seat", seat, _seat_numbers(int(audit["seats"])))
    taxonomy.validate_choice("verdict", verdict, taxonomy.AUDIT_VERDICTS)
    blocking = _non_negative("blocking", blocking)
    major = _non_negative("major", major)
    minor = _non_negative("minor", minor)
    report = _text("report", report)
    if verdict == "pass" and (blocking > 0 or major > 0):
        raise ChanchiError(
            "invalid_value",
            "a pass verdict cannot carry blocking or major findings",
            field="verdict",
            hint="vote pass_with_fixes",
        )
    stamp = now or utc_now()
    with transaction(conn):
        rnd = _open_round(conn, audit_id, round)
        current = _require_seat(conn, rnd["id"], round, seat, status="assigned", action="vote")
        conn.execute(
            "UPDATE audit_seats SET status = 'voted', verdict = ?, blocking = ?, major = ?, "
            "minor = ?, report = ?, updated_at = ? WHERE id = ?",
            (verdict, blocking, major, minor, report, stamp, current["id"]),
        )
    return {
        "audit_id": audit_id,
        "round": round,
        "seat": {
            "seat": seat,
            "spec": _spec(current["agent"], current["model"], current["effort"]),
            "family": current["family"],
            "effort": current["effort"],
            "status": "voted",
            "verdict": verdict,
            "blocking": blocking,
            "major": major,
            "minor": minor,
            "report": report,
        },
    }


def dissent(
    conn: sqlite3.Connection,
    audit_id: int,
    *,
    round: int,  # noqa: A002 - the CLI flag is --round
    seat: int,
    finding: str,
    severity: str,
    decision: str,
    evidence: str,
    now: str | None = None,
) -> dict:
    """Record the orchestrator's confirmed/rejected decision on a lone finding of a voted seat.

    Dissent records apply only when the audit has at least two seats.
    """
    audit = _audit_row(conn, audit_id)
    if int(audit["seats"]) < 2:
        raise ChanchiError(
            "invalid_value",
            "a one-seat audit does not record dissent",
            field="seat",
            hint="fix or reject each finding in the next round brief",
        )
    taxonomy.validate_choice("seat", seat, _seat_numbers(int(audit["seats"])))
    taxonomy.validate_choice("severity", severity, taxonomy.AUDIT_SEVERITIES)
    taxonomy.validate_choice("decision", decision, taxonomy.DISSENT_DECISIONS)
    finding = _text("finding", finding)
    evidence = _text("evidence", evidence)
    stamp = now or utc_now()
    with transaction(conn):
        rnd = _open_round(conn, audit_id, round)
        current = _require_seat(conn, rnd["id"], round, seat, status="voted", action="record a dissent")
        dissent_id = conn.execute(
            "INSERT INTO audit_dissents (seat_id, finding, severity, decision, evidence, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (current["id"], finding, severity, decision, evidence, stamp),
        ).lastrowid
    return {
        "audit_id": audit_id,
        "round": round,
        "seat": seat,
        "dissent": {
            "id": dissent_id,
            "finding": finding,
            "severity": severity,
            "decision": decision,
            "evidence": evidence,
        },
    }


def outcome(
    votes: list, dissents: list, round_no: int, *, seats: int = 3
) -> tuple[str, str | None]:
    """Compute (outcome, escalation) for a round. `seats` defaults to 3, the previous rule."""
    need = _need(seats)
    if len(votes) < need:
        return ("escalated", "quorum")
    fails = sum(1 for v in votes if _field(v, "verdict") == "fail")
    if fails >= need:
        raw = "rework"
    else:
        approvals = sum(1 for v in votes if _is_approval(v))
        blocking_dissent = seats >= 2 and any(
            _field(d, "decision") == "confirmed" and _field(d, "severity") in ("blocking", "major")
            for d in dissents
        )
        raw = "accepted" if approvals >= need and not blocking_dissent else "fix"
    if raw in ("rework", "fix") and round_no == MAX_ROUNDS:
        return ("escalated", "round_cap")
    return (raw, None)


def close_round(
    conn: sqlite3.Connection,
    audit_id: int,
    *,
    round: int,  # noqa: A002 - the CLI flag is --round
    now: str | None = None,
) -> dict:
    """Close an open round once no seat is assigned, computing its outcome and escalation."""
    audit = _audit_row(conn, audit_id)
    stamp = now or utc_now()
    with transaction(conn):
        rnd = _open_round(conn, audit_id, round)
        active = _active_seats(conn, rnd["id"])
        assigned = [r["seat"] for r in active if r["status"] == "assigned"]
        if assigned:
            raise ChanchiError(
                "invalid_transition",
                f"round {round} still has assigned seats: {assigned}",
                field="seat",
                hint="record each seat's vote with `chanchi audit vote` or mark it unavailable first",
            )
        votes = [r for r in active if r["status"] == "voted"]
        dissents = conn.execute(
            "SELECT d.*, s.seat, m.agent, m.model, s.effort FROM audit_dissents d "
            "JOIN audit_seats s ON s.id = d.seat_id JOIN models m ON m.id = s.model_id "
            "WHERE s.round_id = ? ORDER BY s.seat, d.id",
            (rnd["id"],),
        ).fetchall()
        round_outcome, escalation = outcome(votes, dissents, round, seats=int(audit["seats"]))
        audit_closed_at = stamp if round_outcome in ("accepted", "escalated") else None
        conn.execute(
            "UPDATE audit_rounds SET outcome = ?, escalation = ?, closed_at = ? WHERE id = ?",
            (round_outcome, escalation, stamp, rnd["id"]),
        )
        conn.execute(
            "UPDATE audits SET outcome = ?, closed_at = ? WHERE id = ?",
            (round_outcome, audit_closed_at, audit_id),
        )
    result: dict = {
        "audit_id": audit_id,
        "round": round,
        "outcome": round_outcome,
        "escalation": escalation,
        "closed_at": stamp,
        "audit_closed_at": audit_closed_at,
    }
    if round_outcome == "accepted":
        minor_fixes: list[dict] = []
        for row in votes:
            if _is_approval(row) and (row["minor"] or 0) > 0:
                minor_fixes.append(
                    {
                        "kind": "seat",
                        "seat": row["seat"],
                        "spec": _spec(row["agent"], row["model"], row["effort"]),
                        "minor": row["minor"],
                        "report": row["report"],
                    }
                )
        for d in dissents:
            if d["decision"] == "confirmed" and d["severity"] == "minor":
                minor_fixes.append(
                    {
                        "kind": "dissent",
                        "seat": d["seat"],
                        "spec": _spec(d["agent"], d["model"], d["effort"]),
                        "finding": d["finding"],
                        "evidence": d["evidence"],
                    }
                )
        result["minor_fixes"] = minor_fixes
    return result


def next_round(
    conn: sqlite3.Connection,
    audit_id: int,
    *,
    commit: str | None = None,
    version: str | None = None,
    sha256: str | None = None,
    roster: list[dict],
    which: Which = shutil.which,
    now: str | None = None,
    sync_root: Path | None = None,
) -> dict:
    """Open the next round with the same seats when still available, refilling any gaps."""
    audit = _audit_row(conn, audit_id)
    first = conn.execute(
        "SELECT subject_at FROM audit_rounds WHERE audit_id = ? AND round = 1", (audit_id,)
    ).fetchone()
    hash_audit = first is not None and _HASH_SUBJECT.fullmatch(first["subject_at"] or "") is not None
    if hash_audit:
        if commit is not None or version is not None or sha256 is None:
            raise ChanchiError(
                "invalid_value",
                "a hash audit accepts only --sha256",
                field="sha256",
                hint="pass the SHA-256 of the file under SYNC",
            )
        subject_at = _hash_subject(audit["subject_ref"], sha256, sync_root)
    elif sha256 is not None:
        raise ChanchiError(
            "invalid_value",
            "a commit or version audit does not take --sha256",
            field="sha256",
            hint="pass --commit or --version, matching round 1",
        )
    else:
        subject_at = _round_subject(audit["subject_kind"], audit["subject_ref"], commit, version, sync_root)
    prompt, add_dirs, report_dir = _launch_binding(subject_at, audit["subject_ref"], sync_root)
    stamp = now or utc_now()
    with transaction(conn):
        last = conn.execute(
            "SELECT * FROM audit_rounds WHERE audit_id = ? ORDER BY round DESC LIMIT 1", (audit_id,)
        ).fetchone()
        if last is None or last["closed_at"] is None:
            round_label = last["round"] if last is not None else 1
            raise ChanchiError(
                "invalid_transition",
                f"round {round_label} of audit {audit_id} is not closed yet",
                field="round",
                hint="close it with `chanchi audit close` first",
            )
        if last["outcome"] not in ("fix", "rework"):
            raise ChanchiError(
                "invalid_transition",
                f"audit {audit_id} ended with {last['outcome']}; no next round is allowed",
                field="outcome",
            )
        if last["round"] >= MAX_ROUNDS:
            raise ChanchiError(
                "invalid_transition",
                f"audit {audit_id} is already at round {MAX_ROUNDS}",
                field="round",
            )
        next_no = last["round"] + 1
        round_id = conn.execute(
            "INSERT INTO audit_rounds (audit_id, round, subject_at, opened_at) VALUES (?, ?, ?, ?)",
            (audit_id, next_no, subject_at, stamp),
        ).lastrowid
        blocked = _unavailable_specs(conn, audit_id)
        by_seat = {r["seat"]: r for r in _active_seats(conn, last["id"])}
        to_fill: list[int] = []
        carried: set[str] = set()
        avoid = _author_family(conn, audit["author_model_id"])
        for seat in _seat_numbers(int(audit["seats"])):
            prev = by_seat.get(seat)
            if prev is not None:
                stored = _spec(prev["agent"], prev["model"], prev["effort"])
                canon = _spec(prev["canonical_agent"], prev["canonical_model"], prev["canonical_effort"])
                if (
                    harnesses.available(prev["canonical_agent"], which)
                    and prev["canonical_active"]
                    and stored not in blocked
                    and canon not in blocked
                    and stored not in carried
                    and canon not in carried
                ):
                    conn.execute(
                        "INSERT INTO audit_seats (round_id, seat, model_id, effort, status, created_at, updated_at) "
                        "VALUES (?, ?, ?, ?, 'assigned', ?, ?)",
                        (
                            round_id,
                            seat,
                            prev["canonical_model_id"],
                            prev["canonical_effort"],
                            stamp,
                            stamp,
                        ),
                    )
                    carried.add(stored)
                    carried.add(canon)
                else:
                    to_fill.append(seat)
            else:
                to_fill.append(seat)
        skipped: list[dict] = []
        if to_fill:
            _, skipped = _fill(
                conn, round_id, to_fill, roster, audit_id=audit_id, which=which, now=stamp,
                prompt=prompt, add_dirs=add_dirs, avoid_family=avoid,
            )
        return _with_report_dir(
            _finalize_round_open(
                conn, audit_id, next_no, round_id, skipped, stamp, prompt=prompt, add_dirs=add_dirs,
            ),
            report_dir,
        )


# --- read ----------------------------------------------------------------------


def _round_view(conn: sqlite3.Connection, rnd: sqlite3.Row) -> dict:
    seats = []
    rows = conn.execute(
        """
        SELECT s.*, m.agent, m.model,
               CASE WHEN m.alias_of_model_id IS NOT NULL THEN cm.family ELSE m.family END AS family
        FROM audit_seats s
        JOIN models m ON m.id = s.model_id
        LEFT JOIN models cm ON cm.id = m.alias_of_model_id
        WHERE s.round_id = ?
        ORDER BY s.seat, s.id
        """,
        (rnd["id"],),
    ).fetchall()
    for row in rows:
        seat = {
            "seat": row["seat"],
            "spec": _spec(row["agent"], row["model"], row["effort"]),
            "family": row["family"],
            "effort": row["effort"],
            "status": row["status"],
            "verdict": row["verdict"],
            "blocking": row["blocking"],
            "major": row["major"],
            "minor": row["minor"],
            "report": row["report"],
            "reason": row["reason"],
            "dissents": [
                {k: d[k] for k in ("finding", "severity", "decision", "evidence")}
                for d in conn.execute(
                    "SELECT * FROM audit_dissents WHERE seat_id = ? ORDER BY id", (row["id"],)
                )
            ],
        }
        seats.append(seat)
    return {
        "round": rnd["round"],
        "subject_at": rnd["subject_at"],
        "degraded": bool(rnd["degraded"]),
        "outcome": rnd["outcome"],
        "escalation": rnd["escalation"],
        "opened_at": rnd["opened_at"],
        "closed_at": rnd["closed_at"],
        "seats": seats,
    }


def show(conn: sqlite3.Connection, audit_id: int) -> dict:
    """Every round, seat (unavailable ones too), vote, dissent and outcome of one audit."""
    audit = _audit_row(conn, audit_id)
    project = conn.execute("SELECT slug FROM projects WHERE id = ?", (audit["project_id"],)).fetchone()
    change = conn.execute("SELECT ref FROM changes WHERE id = ?", (audit["change_id"],)).fetchone()
    author = conn.execute(
        "SELECT agent, model FROM models WHERE id = ?", (audit["author_model_id"],)
    ).fetchone()
    rounds = conn.execute(
        "SELECT * FROM audit_rounds WHERE audit_id = ? ORDER BY round", (audit_id,)
    ).fetchall()
    return {
        "audit": {
            "id": audit["id"],
            "kind": audit["subject_kind"],
            "ref": audit["subject_ref"],
            "project": project["slug"] if project else None,
            "change": change["ref"] if change else None,
            "author": audit["author_raw"],
            "author_model": f"{author['agent']}:{author['model']}" if author else None,
            "seats": audit["seats"],
            "outcome": audit["outcome"],
            "opened_at": audit["opened_at"],
            "closed_at": audit["closed_at"],
        },
        "rounds": [_round_view(conn, r) for r in rounds],
    }


def list_audits(conn: sqlite3.Connection, *, kind: str | None = None, ref: str | None = None) -> list[dict]:
    if kind is not None:
        taxonomy.validate_choice("kind", kind, taxonomy.AUDIT_SUBJECT_KINDS)
    query = (
        "SELECT a.*, (SELECT COUNT(*) FROM audit_rounds r WHERE r.audit_id = a.id) AS rounds "
        "FROM audits a WHERE 1 = 1"
    )
    params: list = []
    if kind is not None:
        query += " AND a.subject_kind = ?"
        params.append(kind)
    if ref is not None:
        query += " AND a.subject_ref = ?"
        params.append(ref)
    return [
        {
            "id": r["id"],
            "kind": r["subject_kind"],
            "ref": r["subject_ref"],
            "rounds": r["rounds"],
            "outcome": r["outcome"],
            "opened_at": r["opened_at"],
            "closed_at": r["closed_at"],
        }
        for r in conn.execute(query + " ORDER BY a.id", params)
    ]
