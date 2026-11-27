"""Runner, reporting and baseline tests."""

import json

from promptbench.baseline import compare, report_to_state
from promptbench.cases import Case, Suite
from promptbench.runner import Runner

SUITE = Suite(
    name="t",
    cases=[
        Case(id="ok", prompt="p1", scorers=["contains:yes"], tags=["a"]),
        Case(id="bad", prompt="p2", scorers=["contains:nope"], tags=["b"]),
    ],
)


def make_runner():
    responses = {"p1": "yes indeed", "p2": "something else"}
    return Runner(lambda prompt: responses[prompt])


def test_report_totals():
    report = make_runner().run(SUITE)
    assert report.total == 2
    assert report.passed == 1
    assert abs(report.pass_rate - 0.5) < 1e-9
    assert [f.case_id for f in report.failures()] == ["bad"]


def test_by_tag():
    report = make_runner().run(SUITE)
    tags = report.by_tag()
    assert tags["a"]["passed"] == 1
    assert tags["b"]["passed"] == 0


def test_report_json(tmp_path):
    report = make_runner().run(SUITE)
    payload = json.loads(report.to_json())
    assert payload["suite"] == "t"
    assert payload["passed"] == 1


def test_cache_avoids_second_call(tmp_path):
    calls = []

    def model(prompt):
        calls.append(prompt)
        return "yes"

    cache = tmp_path / "cache.json"
    r1 = Runner(model, cache_path=str(cache))
    report1 = r1.run(SUITE)
    n_after_first = len(calls)
    assert report1.passed == 1  # p1 contains "yes", p2 does not

    r2 = Runner(lambda p: "cached-value", cache_path=str(cache))
    report2 = r2.run(SUITE)
    # cached responses reused: identical results, second model never called
    assert report2.pass_rate == report1.pass_rate
    assert all(r.response != "cached-value" for r in report2.results)
    assert len(calls) == n_after_first


def test_repeat_multiplies_scorer_results():
    runner = Runner(lambda prompt: "yes", repeat=3)
    case = SUITE.cases[0]
    result = runner.run_case(case)
    assert len(result.scorer_results) == 3
    assert result.passed


def test_baseline_regression_detection():
    previous = report_to_state(make_runner().run(SUITE))
    # a runner where the previously-passing case now fails
    worse = Runner(lambda prompt: "all wrong")
    current = report_to_state(worse.run(SUITE))
    result = compare(previous, current)
    assert not result.clean
    assert "ok" in [r.case_id for r in result.regressions]

    # improved runner
    better = Runner(lambda prompt: "yes nope" if prompt == "p2" else "yes")
    improved = report_to_state(better.run(SUITE))
    result2 = compare(previous, improved)
    assert result2.clean
    assert "bad" in result2.fixes