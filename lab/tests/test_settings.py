import pytest

from team import settings
from team.errors import AgentStop


def test_defaults_ship_with_every_safeguard_on():
    h = settings.load_harness()
    assert h.permission_on and h.budget_on and h.approval_on
    assert h.max_turns == 12 and h.max_revisions == 2


def test_typo_in_the_file_gives_a_readable_message(home):
    (home / "harness.toml").write_text("max_turns = = 3", encoding="utf-8")
    with pytest.raises(AgentStop, match="harness.toml"):
        settings.load_harness()


@pytest.mark.parametrize("bad", ['"많이"', "0", "true"])
def test_wrong_value_names_the_setting(set_harness, bad):
    set_harness("max_turns = 12", f"max_turns = {bad}")
    with pytest.raises(AgentStop, match="max_turns"):
        settings.load_harness()


def test_missing_setting_is_named(set_harness):
    set_harness("max_revisions = 2", "")
    with pytest.raises(AgentStop, match="max_revisions"):
        settings.load_harness()


def test_unknown_agent_address_is_named():
    with pytest.raises(AgentStop, match="accountant"):
        settings.address_of("accountant")
