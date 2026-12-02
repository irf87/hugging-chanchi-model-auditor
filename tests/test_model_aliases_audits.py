"""Audit seats respect canonical identity when models are aliased."""

import pytest

from chanchi import audits, catalog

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