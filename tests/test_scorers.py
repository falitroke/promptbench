"""Scorer registry and behaviour tests."""

import pytest

from promptbench.cases import Case
from promptbench.scorers import resolve_scorer, score_case

CASE = Case(id="t", prompt="p", scorers=[])


def check(spec, response):
    scorer = resolve_scorer(spec)
    return scorer.fn(CASE, response)


def test_contains():
    assert check("contains:refund", "Your REFUND arrives in 30 days") == (True, "")
    passed, detail = check("contains:refund", "shipping info")
    assert not passed and "missing" in detail


def test_not_contains():
    assert check("not_contains:error", "all good")[0]
    assert not check("not_contains:error", "an error occurred")[0]


def test_exact():
    assert check("exact:42", "  42 \n")[0]
    assert not check("exact:42", "43")[0]


def test_regex():
    assert check("regex:\\d{3}-\\d{4}", "call 555-1234")[0]
    assert not check("regex:^start", "end start")[0]


def test_not_regex():
    assert check("not_regex:<script>", "plain text")[0]
    assert not check("not_regex:<script>", "<script>x</script>")[0]


def test_json():
    assert check("json", '{"a": 1}')[0]
    assert not check("json", "{oops")[0]


def test_json_key():
    assert check("json_key:status", '{"status": "ok"}')[0]
    assert not check("json_key:status", '{"other": 1}')[0]
    assert not check("json_key:status", "not json")[0]


def test_lengths():
    assert check("max_length:5", "abc")[0]
    assert not check("max_length:2", "abc")[0]
    assert check("min_length:3", "abc")[0]
    assert not check("min_length:4", "abc")[0]


def test_unknown_scorer_raises():
    with pytest.raises(ValueError):
        resolve_scorer("fuzzy:match")
    with pytest.raises(ValueError):
        resolve_scorer("max_length:abc")


def test_score_case_aggregates():
    case = Case(id="t", prompt="p", scorers=["contains:yes", "max_length:100"])
    results = score_case(case, "yes indeed")
    assert all(r["passed"] for r in results)
    assert len(results) == 2

    results = score_case(case, "nope but a very long response indeed")
    assert any(not r["passed"] for r in results)