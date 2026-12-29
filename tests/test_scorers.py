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


class _FakeEntryPoint:
    def __init__(self, name, obj):
        self.name = name
        self._obj = obj

    def load(self):
        return self._obj


class _FakeEntryPoints:
    def __init__(self, mapping):
        self._mapping = mapping

    def select(self, group):
        return list(self._mapping.get(group, ()))


def test_entry_point_scorer_bool_and_numeric(monkeypatch):
    import promptbench.scorers as scorers_mod

    def starts_with_ok(case, response):
        ok = response.startswith("OK")
        return ok, "" if ok else "must start with OK"

    def ratio_score(case, response):
        return (1.0, "exact match") if response == "perfect" else (0.5, "partial match")

    monkeypatch.setattr(
        scorers_mod,
        "entry_points",
        lambda: _FakeEntryPoints(
            {
                scorers_mod.ENTRY_POINT_GROUP: [
                    _FakeEntryPoint("starts_ok", starts_with_ok),
                    _FakeEntryPoint("ratio", ratio_score),
                ]
            }
        ),
    )

    assert check("starts_ok", "OK: done") == (True, "")
    assert check("starts_ok", "NOPE") == (False, "must start with OK")
    assert check("ratio", "perfect") == (True, "exact match")
    assert check("ratio", "almost") == (False, "partial match")


def test_entry_point_scorer_factory_with_arg(monkeypatch):
    import promptbench.scorers as scorers_mod

    def has_word_factory(word):
        def scorer(case, response):
            ok = word in response.split()
            return (1.0, "") if ok else (0.0, f"missing word {word!r}")

        return scorer

    monkeypatch.setattr(
        scorers_mod,
        "entry_points",
        lambda: _FakeEntryPoints(
            {
                scorers_mod.ENTRY_POINT_GROUP: [
                    _FakeEntryPoint("has_word", has_word_factory),
                ]
            }
        ),
    )

    assert check("has_word:hello", "hello world") == (True, "")
    assert check("has_word:hello", "helloworld") == (False, "missing word 'hello'")


def test_entry_point_scorer_invalid_return_raises(monkeypatch):
    import promptbench.scorers as scorers_mod

    monkeypatch.setattr(
        scorers_mod,
        "entry_points",
        lambda: _FakeEntryPoints(
            {
                scorers_mod.ENTRY_POINT_GROUP: [
                    _FakeEntryPoint("bad_tuple", lambda c, r: "oops"),
                    _FakeEntryPoint("bad_score", lambda c, r: ("high", "nope")),
                ]
            }
        ),
    )

    with pytest.raises(TypeError, match="2-tuple"):
        check("bad_tuple", "x")
    with pytest.raises(TypeError, match="bool or number"):
        check("bad_score", "x")