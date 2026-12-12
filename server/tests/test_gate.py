import inspect

import pytest

import gate
from tiers import Policy, Record

CLOUD, HOME = Policy.from_text("open"), Policy.from_text("open,local")


def everything():
    for tier in ("none", "local", "open"):
        yield Record(tier, {"from": tier})


def test_only_allowed_tiers_get_out():
    assert gate.guard(CLOUD, everything)() == {"count": 1, "results": [{"from": "open"}]}
    assert gate.guard(HOME, everything)()["count"] == 2


def test_hidden_looks_the_same_as_missing():
    def hidden():
        yield Record("none", {"secret": 1})

    def missing():
        return []

    assert gate.guard(CLOUD, hidden)() == gate.guard(CLOUD, missing)()


@pytest.mark.parametrize("output", [{"secret": "wisteria"}, "wisteria", [{"secret": "wisteria"}], [("open", "wisteria")],
                                    [Record("open", {}), "wisteria"], None, 7])
def test_output_with_no_tier_is_refused(output):
    def careless():
        return output

    assert gate.guard(CLOUD, careless)() == {"error": gate.FAILED}


def test_an_error_doesnt_say_what_it_was():
    def clumsy():
        yield Record("open", {"fine": 1})
        raise ValueError("couldn't read 'wisteria'")

    assert gate.guard(CLOUD, clumsy)() == {"error": gate.FAILED}


def test_private_records_dont_use_up_the_limit():
    def many():
        yield from (Record("none", {}) for _ in range(500))
        yield Record("open", {"found": 1})

    assert gate.guard(CLOUD, many)()["count"] == 1


def test_the_model_still_sees_the_real_arguments():
    def tool(query: str, days: int = 3):
        """What it does."""

    guarded = gate.guard(CLOUD, tool)
    assert list(inspect.signature(guarded).parameters) == ["query", "days"]
    assert guarded.__doc__ == "What it does."
