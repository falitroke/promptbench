"""Suite loading and filtering tests."""

import json

import pytest

from promptbench.cases import Case, Suite, load_suite, save_suite


def write_suite(tmp_path, payload):
    path = tmp_path / "suite.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def test_load_suite(tmp_path):
    path = write_suite(
        tmp_path,
        {
            "name": "demo",
            "cases": [
                {
                    "id": "c1",
                    "prompt": "hi",
                    "scorers": ["contains:hi"],
                    "tags": ["greet"],
                    "metadata": {"note": "smoke"},
                }
            ],
        },
    )
    suite = load_suite(path)
    assert suite.name == "demo"
    assert suite.cases[0].id == "c1"
    assert suite.cases[0].tags == ["greet"]


def test_empty_suite_raises(tmp_path):
    path = write_suite(tmp_path, {"cases": []})
    with pytest.raises(ValueError):
        load_suite(path)


def test_duplicate_ids_raise(tmp_path):
    path = write_suite(
        tmp_path,
        {"cases": [{"id": "x", "prompt": "a"}, {"id": "x", "prompt": "b"}]},
    )
    with pytest.raises(ValueError):
        load_suite(path)


def test_filter_tags(tmp_path):
    path = write_suite(
        tmp_path,
        {
            "cases": [
                {"id": "a", "prompt": "p", "tags": ["billing"]},
                {"id": "b", "prompt": "p", "tags": ["greet"]},
            ]
        },
    )
    suite = load_suite(path).filter_tags(["billing"])
    assert [c.id for c in suite.cases] == ["a"]


def test_save_roundtrip(tmp_path):
    suite = Suite(
        name="rt",
        cases=[Case(id="c", prompt="p", scorers=["json"], tags=["t"], metadata={"k": "v"})],
    )
    path = tmp_path / "out.json"
    save_suite(suite, path)
    loaded = load_suite(path)
    assert loaded.name == "rt"
    assert loaded.cases[0].metadata == {"k": "v"}