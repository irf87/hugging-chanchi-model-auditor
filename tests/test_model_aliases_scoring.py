"""Scoring merges aliased executor rows onto the canonical spec."""

import pytest

from chanchi import catalog, scoring
from chanchi.errors import ChanchiError

CANON = "claude:sonnet:medium"
OLD = "claude:legacy-sonnet:medium"


def _legacy_id(conn):
    return conn.execute("SELECT id FROM models WHERE model = 'legacy-sonnet'").fetchone()[0]


def test_aliased_sessions_merge_into_canonical_stats(recorder):
    catalog.add_model(recorder.conn, agent="claude", model="legacy-sonnet", cost_tier=2, efforts=["medium"])
    recorder.change("c1")
    for ref in ("S1", "S2"):
        recorder.session("c1", ref, OLD)
    recorder.session("c1", "S3", CANON)
    catalog.set_alias(recorder.conn, spec="claude:legacy-sonnet", canonical="claude:sonnet", effort="medium")
    by_model = {r["spec"]: r for r in scoring.stats(recorder.conn, by="model")["rows"]}
    assert by_model[CANON]["n"] == 3
    assert OLD not in by_model
    by_type = scoring.stats(recorder.conn, by="task-type", spec=CANON)["rows"]
    assert by_type and by_type[0]["n"] == 3


def test_recommend_uses_merged_population(recorder):
    catalog.add_model(recorder.conn, agent="claude", model="legacy-sonnet", cost_tier=2, efforts=["medium"])
    recorder.change("c1")
    for ref in ("S1", "S2"):
        recorder.session("c1", ref, OLD)
    recorder.session("c1", "S3", CANON)
    catalog.set_alias(recorder.conn, spec="claude:legacy-sonnet", canonical="claude:sonnet", effort="medium")
    result = scoring.recommend(
        recorder.conn, task_type="ui-component", complexity="medium", available=[CANON]
    )
    assert result["candidates"][0]["n"] == 3
    assert result["recommendation"]["spec"] == CANON
    with pytest.raises(ChanchiError):
        scoring.recommend(
            recorder.conn, task_type="ui-component", complexity="medium", available=[OLD]
        )


def test_clear_alias_restores_split(recorder):
    catalog.add_model(recorder.conn, agent="claude", model="legacy-sonnet", cost_tier=2, efforts=["medium"])
    recorder.change("c1")
    for ref in ("S1", "S2", "S3"):
        recorder.session("c1", ref, OLD)
    catalog.set_alias(recorder.conn, spec="claude:legacy-sonnet", canonical="claude:sonnet", effort="medium")
    catalog.clear_alias(recorder.conn, spec="claude:legacy-sonnet")
    by_model = {r["spec"]: r for r in scoring.stats(recorder.conn, by="model")["rows"]}
    assert by_model[OLD]["n"] == 3
    assert CANON not in by_model


def test_planner_stats_merge_and_clear_split(recorder):
    catalog.add_model(recorder.conn, agent="claude", model="legacy-sonnet", cost_tier=2, efforts=["medium"])
    recorder.change("c1", planner="claude:legacy-sonnet:medium")
    recorder.session("c1", "S1", "claude:haiku:low")
    for ref in ("c2", "c3"):
        recorder.change(ref, planner="claude:sonnet:medium")
        recorder.session(ref, "S1", "claude:haiku:low")
    catalog.set_alias(recorder.conn, spec="claude:legacy-sonnet", canonical="claude:sonnet", effort="medium")
    merged = {r["spec"]: r for r in scoring.stats(recorder.conn, role="planner", by="model")["rows"]}
    assert merged["claude:sonnet:medium"]["n"] == 3
    assert "claude:legacy-sonnet:medium" not in merged
    catalog.clear_alias(recorder.conn, spec="claude:legacy-sonnet")
    split = {r["spec"]: r for r in scoring.stats(recorder.conn, role="planner", by="model")["rows"]}
    assert split["claude:legacy-sonnet:medium"]["n"] == 1
    assert split["claude:sonnet:medium"]["n"] == 2


def test_merged_executor_row_uses_canonical_cost_tier(recorder):
    catalog.add_model(recorder.conn, agent="claude", model="legacy-sonnet", cost_tier=1, efforts=["medium"])
    catalog.set_model(recorder.conn, spec="claude:sonnet", cost_tier=3)
    recorder.change("c1")
    recorder.session("c1", "S1", OLD)
    catalog.set_alias(recorder.conn, spec="claude:legacy-sonnet", canonical="claude:sonnet", effort="medium")
    rows = scoring.stats(recorder.conn, by="model")["rows"]
    assert len(rows) == 1
    assert rows[0]["spec"] == CANON and rows[0]["n"] == 1
    assert rows[0]["cost_tier"] == 3