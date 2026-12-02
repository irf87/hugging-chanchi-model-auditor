"""Audit seats respect canonical identity when models are aliased."""

import pytest

from chanchi import audits, catalog, sync

ALL = ["low", "medium", "high"]
ON_PATH = {"claude", "agy", "opencode"}


def which_with(*present):
    return lambda name: f"/bin/{name}" if name in present else None


@pytest.fixture
def cat(conn):
    catalog.add_model(conn, agent="claude", model="sonnet", cost_tier=2, efforts=ALL)
    catalog.add_model(conn, agent="agy", model="gemini-4-neon-high", cost_tier=2, efforts=["high"])
    catalog.add_model(conn, agent="opencode", model="opencode-go/minimax-m3", cost_tier=1)
    catalog.add_model(conn, agent="claude", model="legacy-sonnet", cost_tier=2, efforts=ALL)
    catalog.set_alias(conn, spec="claude:legacy-sonnet", canonical="claude:sonnet", effort="medium")
    return conn


def test_author_family_fail_closed(cat):
    row = cat.execute("SELECT id FROM models WHERE model = 'legacy-sonnet'").fetchone()
    cat.execute("UPDATE models SET family = 'anthropic' WHERE id = ?", (row["id"],))
    cat.execute("UPDATE models SET family = NULL WHERE model = 'sonnet'")
    assert audits._author_family(cat, row["id"]) is None


def test_unavailable_aliased_seat_blocks_canonical(cat):
    legacy_id = cat.execute("SELECT id FROM models WHERE model = 'legacy-sonnet'").fetchone()[0]
    audit_id = cat.execute(
        "INSERT INTO audits (subject_kind, subject_ref, author_raw, seats, opened_at) "
        "VALUES ('design', 'd.md', 'claude:opus', 1, 't')"
    ).lastrowid
    round_id = cat.execute(
        "INSERT INTO audit_rounds (audit_id, round, subject_at, opened_at) VALUES (?, 1, 'abc', 't')",
        (audit_id,),
    ).lastrowid
    cat.execute(
        "INSERT INTO audit_seats (round_id, seat, model_id, effort, status, reason, created_at, updated_at) "
        "VALUES (?, 1, ?, 'medium', 'unavailable', 'away', 't', 't')",
        (round_id, legacy_id),
    )
    blocked = audits._unavailable_specs(cat, audit_id)
    assert "claude:legacy-sonnet:medium" in blocked
    assert "claude:sonnet:medium" in blocked


def test_taken_alias_prevents_second_canonical_seat(cat):
    legacy_id = cat.execute("SELECT id FROM models WHERE model = 'legacy-sonnet'").fetchone()[0]
    audit_id = cat.execute(
        "INSERT INTO audits (subject_kind, subject_ref, author_raw, seats, opened_at) "
        "VALUES ('design', 'd.md', 'claude:opus', 2, 't')"
    ).lastrowid
    round_id = cat.execute(
        "INSERT INTO audit_rounds (audit_id, round, subject_at, opened_at) VALUES (?, 1, 'abc', 't')",
        (audit_id,),
    ).lastrowid
    cat.execute(
        "INSERT INTO audit_seats (round_id, seat, model_id, effort, status, created_at, updated_at) "
        "VALUES (?, 1, ?, 'medium', 'assigned', 't', 't')",
        (round_id, legacy_id),
    )
    roster = [{"harness": "claude", "model": "sonnet", "effort": "medium"}]
    _, skipped = audits._fill(cat, round_id, [2], roster, audit_id=audit_id, which=which_with("claude"))
    assert skipped and skipped[0]["reason"] == "already_seated"


def test_candidates_hint_for_inactive_alias(cat):
    roster = [{"harness": "claude", "model": "legacy-sonnet", "effort": "medium"}]
    _, skipped = audits._candidates(cat, roster, set(), set(), which_with("claude"))
    assert skipped[0]["hint"] == "use claude:sonnet:medium instead"


def _open_audit(conn, **kw):
    args = {"kind": "design", "ref": "docs/designs/x.md", "author": "claude:opus:high", "commit": "abc123"}
    args.update(kw)
    return audits.open_audit(conn, roster=sync.BUILTIN_ROSTER, which=which_with(*ON_PATH), **args)


def _vote_rework(conn, audit_id, seat, *, round_no=1):
    audits.vote(
        conn, audit_id, round=round_no, seat=seat, verdict="fail",
        blocking=1, major=0, minor=0, report=f"/tmp/r{round_no}{seat}.md",
    )


def test_next_round_carries_aliased_seat_to_canonical(cat):
    legacy_id = cat.execute("SELECT id FROM models WHERE model = 'legacy-sonnet'").fetchone()[0]
    sonnet_id = cat.execute("SELECT id FROM models WHERE model = 'sonnet'").fetchone()[0]
    opened = _open_audit(cat, seats=1)
    round_id = cat.execute(
        "SELECT id FROM audit_rounds WHERE audit_id = ? ORDER BY round DESC LIMIT 1", (opened["audit_id"],)
    ).fetchone()[0]
    cat.execute(
        "UPDATE audit_seats SET model_id = ?, effort = 'medium' WHERE round_id = ? AND seat = 1",
        (legacy_id, round_id),
    )
    _vote_rework(cat, opened["audit_id"], 1)
    assert audits.close_round(cat, opened["audit_id"], round=1)["outcome"] == "rework"
    nxt = audits.next_round(
        cat, opened["audit_id"], commit="def456", roster=sync.BUILTIN_ROSTER, which=which_with("claude"),
    )
    seated = [s for s in nxt["seats"] if s["status"] != "unavailable"]
    assert len(seated) == 1
    assert seated[0]["spec"] == "claude:sonnet:medium"
    round_id = cat.execute(
        "SELECT id FROM audit_rounds WHERE audit_id = ? AND round = ?",
        (opened["audit_id"], nxt["round"]),
    ).fetchone()[0]
    row = cat.execute(
        "SELECT model_id, effort FROM audit_seats WHERE round_id = ?", (round_id,)
    ).fetchone()
    assert (row["model_id"], row["effort"]) == (sonnet_id, "medium")


def test_next_round_collapses_duplicate_canonical_carries(cat):
    catalog.add_model(cat, agent="claude", model="legacy-2", cost_tier=2, efforts=ALL)
    catalog.set_alias(cat, spec="claude:legacy-2", canonical="claude:sonnet", effort="medium")
    legacy_ids = [
        cat.execute("SELECT id FROM models WHERE model = ?", (name,)).fetchone()[0]
        for name in ("legacy-sonnet", "legacy-2")
    ]
    opened = _open_audit(cat, seats=2)
    round_id = cat.execute(
        "SELECT id FROM audit_rounds WHERE audit_id = ? ORDER BY round DESC LIMIT 1", (opened["audit_id"],)
    ).fetchone()[0]
    for seat, model_id in enumerate(legacy_ids, start=1):
        cat.execute(
            "UPDATE audit_seats SET model_id = ?, effort = 'medium' WHERE round_id = ? AND seat = ?",
            (model_id, round_id, seat),
        )
    for seat in (1, 2):
        _vote_rework(cat, opened["audit_id"], seat)
    assert audits.close_round(cat, opened["audit_id"], round=1)["outcome"] == "rework"
    nxt = audits.next_round(
        cat, opened["audit_id"], commit="def456", roster=sync.BUILTIN_ROSTER, which=which_with("claude"),
    )
    canon_specs = [s["spec"] for s in nxt["seats"] if s["spec"] == "claude:sonnet:medium"]
    assert len(canon_specs) == 1


def test_active_seats_and_round_view_fail_closed_family(cat):
    legacy_id = cat.execute("SELECT id FROM models WHERE model = 'legacy-sonnet'").fetchone()[0]
    sonnet_id = cat.execute("SELECT id FROM models WHERE model = 'sonnet'").fetchone()[0]
    cat.execute("UPDATE models SET family = 'anthropic' WHERE id = ?", (legacy_id,))
    cat.execute("UPDATE models SET family = NULL WHERE id = ?", (sonnet_id,))
    audit_id = cat.execute(
        "INSERT INTO audits (subject_kind, subject_ref, author_raw, seats, opened_at) "
        "VALUES ('design', 'd.md', 'claude:opus', 1, 't')"
    ).lastrowid
    round_id = cat.execute(
        "INSERT INTO audit_rounds (audit_id, round, subject_at, opened_at) VALUES (?, 1, 'abc', 't')",
        (audit_id,),
    ).lastrowid
    cat.execute(
        "INSERT INTO audit_seats (round_id, seat, model_id, effort, status, created_at, updated_at) "
        "VALUES (?, 1, ?, 'medium', 'assigned', 't', 't')",
        (round_id, legacy_id),
    )
    active = audits._active_seats(cat, round_id)
    assert len(active) == 1 and active[0]["family"] is None
    rnd = cat.execute("SELECT * FROM audit_rounds WHERE id = ?", (round_id,)).fetchone()
    view = audits._round_view(cat, rnd)
    assert view["seats"][0]["family"] is None

    cat.execute("UPDATE models SET family = 'anthropic' WHERE id = ?", (sonnet_id,))
    active2 = audits._active_seats(cat, round_id)
    view2 = audits._round_view(cat, rnd)
    assert active2[0]["family"] == "anthropic"
    assert view2["seats"][0]["family"] == "anthropic"