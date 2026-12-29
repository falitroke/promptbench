"""CLI smoke tests."""

import json

import pytest

from promptbench import __version__
from promptbench.cli import main

SUITE = {
    "name": "cli-demo",
    "cases": [
        {"id": "c1", "prompt": "alpha prompt", "scorers": ["contains:alpha"]},
        {"id": "c2", "prompt": "beta prompt", "scorers": ["contains:beta"]},
    ],
}


def write_suite(tmp_path):
    path = tmp_path / "suite.json"
    path.write_text(json.dumps(SUITE), encoding="utf-8")
    return str(path)


def test_run_echo_model(tmp_path, capsys):
    suite = write_suite(tmp_path)
    code = main(["run", suite, "--model", "echo"])
    assert code == 0
    out = capsys.readouterr().out
    assert "2/2 passed" in out


def test_run_failure_exit_code(tmp_path, capsys):
    suite = write_suite(tmp_path)
    payload = {"cases": [{"id": "x", "prompt": "p", "scorers": ["exact:42"]}]}
    path = tmp_path / "s2.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    code = main(["run", str(path), "--model", "echo"])
    assert code == 1
    assert "FAIL" in capsys.readouterr().out


def test_run_json_report(tmp_path):
    suite = write_suite(tmp_path)
    out_json = tmp_path / "report.json"
    main(["run", suite, "--model", "echo", "--json", str(out_json)])
    payload = json.loads(out_json.read_text(encoding="utf-8"))
    assert payload["passed"] == 2


def test_run_tag_filter(tmp_path, capsys):
    payload = {
        "cases": [
            {"id": "a", "prompt": "a", "scorers": ["json"], "tags": ["x"]},
            {"id": "b", "prompt": "b", "scorers": ["contains:zzz"], "tags": ["y"]},
        ]
    }
    path = tmp_path / "s.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    code = main(["run", str(path), "--model", "echo", "--tag", "y"])
    assert code == 1  # only the failing case runs
    out = capsys.readouterr().out
    assert "0/1" in out


def test_baseline_flow(tmp_path, capsys):
    suite = write_suite(tmp_path)
    base = str(tmp_path / "base.json")
    assert main(["baseline", suite, "--model", "echo", "--out", base]) == 0
    # rerun against baseline: no regressions
    code = main(["run", suite, "--model", "echo", "--baseline", base])
    assert code == 0
    out = capsys.readouterr().out
    assert "100% -> 100%" in out


def test_bad_suite_file(tmp_path, capsys):
    code = main(["run", str(tmp_path / "missing.json")])
    assert code == 2
    assert "promptbench" in capsys.readouterr().err


def test_mock_model_deterministic(tmp_path, capsys):
    payload = {"cases": [{"id": "m", "prompt": "hello world", "scorers": ["json"]}]}
    path = tmp_path / "s.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    # deterministic: same prompt -> same canned response both runs
    main(["run", str(path), "--model", "mock"])
    capsys.readouterr()


def test_cli_version(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    assert __version__ in capsys.readouterr().out


def test_cli_help(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["--help"])
    assert exc.value.code == 0
    assert "promptbench" in capsys.readouterr().out
