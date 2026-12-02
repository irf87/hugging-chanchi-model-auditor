"""Model alias catalog behavior."""

import pytest

from chanchi import catalog, modelspec
from chanchi.errors import ChanchiError
from helpers import Recorder


def _add_old(conn, name="legacy-sonnet"):
    return catalog.add_model(conn, agent="claude", model=name, cost_tier=2, efforts=["low", "medium", "high"])


def test_set_and_clear_alias(seeded):
    _add_old(seeded)
    aliased = catalog.set_alias(seeded, spec="claude:legacy-sonnet", canonical="claude:sonnet", effort="medium")
    assert aliased["active"] is False
    assert aliased["alias_of"] == "claude:sonnet"
    assert aliased["alias_effort"] == "medium"
    assert "claude:legacy-sonnet" not in [m["spec"] for m in catalog.list_models(seeded)]
    assert "claude:legacy-sonnet" in [m["spec"] for m in catalog.list_models(seeded, include_inactive=True)]
    cleared = catalog.clear_alias(seeded, spec="claude:legacy-sonnet")
    assert cleared["alias_of"] is None and cleared["alias_effort"] is None
    assert cleared["active"] is False


def test_set_alias_without_effort(seeded):
    _add_old(seeded, "old-haiku")
    out = catalog.set_alias(seeded, spec="claude:old-haiku", canonical="claude:haiku")
    assert out["alias_effort"] is None


def test_refuse_active_while_aliased(seeded):
    _add_old(seeded)
    catalog.set_alias(seeded, spec="claude:legacy-sonnet", canonical="claude:sonnet")
    with pytest.raises(ChanchiError) as info:
        catalog.set_model(seeded, spec="claude:legacy-sonnet", active=True)
    assert info.value.field == "active"
    assert "--clear" in info.value.hint


def test_resolve_model_canonical_hint(seeded):
    _add_old(seeded)
    catalog.set_alias(seeded, spec="claude:legacy-sonnet", canonical="claude:sonnet", effort="high")
    with pytest.raises(ChanchiError) as info:
        catalog.resolve_model(seeded, "claude:legacy-sonnet", role="executor")
    assert info.value.hint == f"use {modelspec.format_spec('claude', 'sonnet', 'high')} instead"


@pytest.mark.parametrize("spec", ["human", "human:human"])
def test_alias_rejects_human(seeded, spec):
    with pytest.raises(ChanchiError) as info:
        catalog.set_alias(seeded, spec=spec, canonical="claude:sonnet")
    assert info.value.field == "spec"


def test_alias_rejections(seeded):
    _add_old(seeded)
    catalog.add_model(seeded, agent="agy", model="old-flash", cost_tier=1, efforts=["high"])
    with pytest.raises(ChanchiError) as info:
        catalog.set_alias(seeded, spec="claude:legacy-sonnet", canonical="agy:old-flash")
    assert info.value.field == "canonical"
    with pytest.raises(ChanchiError) as info:
        catalog.set_alias(seeded, spec="claude:sonnet", canonical="claude:sonnet")
    assert info.value.field == "canonical"
    catalog.set_alias(seeded, spec="claude:legacy-sonnet", canonical="claude:sonnet")
    catalog.add_model(seeded, agent="claude", model="mid", cost_tier=1, efforts=["medium"])
    catalog.set_alias(seeded, spec="claude:mid", canonical="claude:sonnet")
    with pytest.raises(ChanchiError) as info:
        catalog.set_alias(seeded, spec="claude:sonnet", canonical="claude:haiku")
    assert info.value.field == "spec"
    catalog.add_model(seeded, agent="claude", model="legacy-2", cost_tier=1)
    with pytest.raises(ChanchiError) as info:
        catalog.set_alias(seeded, spec="claude:legacy-2", canonical="claude:legacy-sonnet")
    assert info.value.field == "canonical"
    catalog.set_model(seeded, spec="claude:sonnet", active=False)
    with pytest.raises(ChanchiError) as info:
        catalog.set_alias(seeded, spec="claude:legacy-sonnet", canonical="claude:sonnet")
    assert info.value.field == "canonical"


def test_alias_effort_validation(seeded):
    _add_old(seeded)
    with pytest.raises(ChanchiError) as info:
        catalog.set_alias(seeded, spec="claude:legacy-sonnet", canonical="claude:sonnet", effort="turbo")
    assert info.value.field == "effort"
    catalog.add_model(seeded, agent="opencode", model="free", cost_tier=1)
    with pytest.raises(ChanchiError) as info:
        catalog.set_alias(seeded, spec="claude:legacy-sonnet", canonical="opencode:free", effort="low")
    assert info.value.field == "canonical"
    catalog.add_model(seeded, agent="claude", model="no-efforts", cost_tier=1)
    catalog.add_model(seeded, agent="claude", model="bare", cost_tier=1)
    with pytest.raises(ChanchiError) as info:
        catalog.set_alias(seeded, spec="claude:bare", canonical="claude:no-efforts", effort="low")
    assert info.value.field == "effort"


def test_alias_effort_conflicts_with_history(seeded, git_repo):
    _add_old(seeded)
    rec = Recorder(seeded)
    rec.change("c1", planner="claude:legacy-sonnet:low")
    with pytest.raises(ChanchiError) as info:
        catalog.set_alias(seeded, spec="claude:legacy-sonnet", canonical="claude:sonnet", effort="medium")
    assert info.value.field == "effort"
    rec.session("c1", "S1", "claude:legacy-sonnet:high")
    with pytest.raises(ChanchiError) as info:
        catalog.set_alias(seeded, spec="claude:legacy-sonnet", canonical="claude:sonnet", effort="medium")
    assert info.value.field == "effort"


def test_narrowing_canonical_efforts_with_alias(seeded):
    _add_old(seeded)
    catalog.set_alias(seeded, spec="claude:legacy-sonnet", canonical="claude:sonnet", effort="medium")
    with pytest.raises(ChanchiError) as info:
        catalog.set_model(seeded, spec="claude:sonnet", efforts=["low", "high"])
    assert info.value.field == "efforts"


def test_alias_effort_outside_canonical_list(seeded):
    catalog.add_model(seeded, agent="claude", model="high-only", cost_tier=2, efforts=["high"])
    _add_old(seeded)
    with pytest.raises(ChanchiError) as info:
        catalog.set_alias(seeded, spec="claude:legacy-sonnet", canonical="claude:high-only", effort="low")
    assert info.value.field == "effort"
    assert info.value.valid_values == ["high"]


def test_clearing_canonical_efforts_with_alias(seeded):
    _add_old(seeded)
    catalog.set_alias(seeded, spec="claude:legacy-sonnet", canonical="claude:sonnet", effort="medium")
    with pytest.raises(ChanchiError) as info:
        catalog.set_model(seeded, spec="claude:sonnet", efforts=[])
    assert info.value.field == "efforts"


def test_executor_only_effort_conflict(seeded, git_repo):
    _add_old(seeded)
    rec = Recorder(seeded)
    rec.change("c1", planner="human")
    rec.session("c1", "S1", "claude:legacy-sonnet:low")
    with pytest.raises(ChanchiError) as info:
        catalog.set_alias(seeded, spec="claude:legacy-sonnet", canonical="claude:sonnet", effort="high")
    assert info.value.field == "effort"