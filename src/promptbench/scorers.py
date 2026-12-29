"""Deterministic scorers.

A scorer takes ``(case, response)`` and returns ``(passed, detail)``.
Scorers are referenced from suite files by short names:

- ``contains:<text>``          response must contain text (case-insensitive)
- ``not_contains:<text>``      response must NOT contain text
- ``exact:<text>``             response must equal text after strip
- ``regex:<pattern>``          response must match pattern
- ``not_regex:<pattern>``      response must NOT match pattern
- ``json``                     response must parse as JSON
- ``json_key:<key>``           response must be JSON containing key
- ``max_length:<n>``           response no longer than n characters
- ``min_length:<n>``           response at least n characters

Custom scorers can be registered through the ``promptbench.scorers`` Python
entry point group without modifying this package. A plugin scorer accepts
``(case, response)`` and returns ``(passed_or_score, detail)``, where a
``bool`` indicates pass/fail and a numeric score passes when ``score >= 1.0``.
When referenced with an argument (``my_scorer:arg``), the entry point is
called as a factory ``factory(arg)`` returning the ``(case, response)``
callable.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from importlib.metadata import entry_points
from typing import Any, Callable, Dict, Tuple

from .cases import Case

ENTRY_POINT_GROUP = "promptbench.scorers"


@dataclass(frozen=True)
class Scorer:
    name: str
    fn: Callable[[Case, str], Tuple[bool, str]]


# ------------------------------------------------------------------ builtins


def _contains(text: str) -> Callable[[Case, str], Tuple[bool, str]]:
    def scorer(case: Case, response: str) -> Tuple[bool, str]:
        ok = text.lower() in response.lower()
        return ok, "" if ok else f"missing {text!r}"

    return scorer


def _not_contains(text: str) -> Callable[[Case, str], Tuple[bool, str]]:
    def scorer(case: Case, response: str) -> Tuple[bool, str]:
        ok = text.lower() not in response.lower()
        return ok, "" if ok else f"unexpectedly contains {text!r}"

    return scorer


def _exact(text: str) -> Callable[[Case, str], Tuple[bool, str]]:
    def scorer(case: Case, response: str) -> Tuple[bool, str]:
        ok = response.strip() == text
        return ok, "" if ok else f"expected {text!r}, got {response.strip()[:60]!r}"

    return scorer


def _regex(pattern: str) -> Callable[[Case, str], Tuple[bool, str]]:
    rx = re.compile(pattern)

    def scorer(case: Case, response: str) -> Tuple[bool, str]:
        ok = rx.search(response) is not None
        return ok, "" if ok else f"no match for /{pattern}/"

    return scorer


def _not_regex(pattern: str) -> Callable[[Case, str], Tuple[bool, str]]:
    rx = re.compile(pattern)

    def scorer(case: Case, response: str) -> Tuple[bool, str]:
        ok = rx.search(response) is None
        return ok, "" if ok else f"unexpected match for /{pattern}/"

    return scorer


def _json(case: Case, response: str) -> Tuple[bool, str]:
    try:
        json.loads(response)
        return True, ""
    except (json.JSONDecodeError, ValueError) as exc:
        return False, f"invalid JSON: {exc}"


def _json_key(key: str) -> Callable[[Case, str], Tuple[bool, str]]:
    def scorer(case: Case, response: str) -> Tuple[bool, str]:
        try:
            payload = json.loads(response)
        except (json.JSONDecodeError, ValueError):
            return False, "invalid JSON"
        if isinstance(payload, dict) and key in payload:
            return True, ""
        return False, f"missing key {key!r}"

    return scorer


def _max_length(n: int) -> Callable[[Case, str], Tuple[bool, str]]:
    def scorer(case: Case, response: str) -> Tuple[bool, str]:
        ok = len(response) <= n
        return ok, "" if ok else f"{len(response)} chars > {n}"

    return scorer


def _min_length(n: int) -> Callable[[Case, str], Tuple[bool, str]]:
    def scorer(case: Case, response: str) -> Tuple[bool, str]:
        ok = len(response) >= n
        return ok, "" if ok else f"{len(response)} chars < {n}"

    return scorer


# ----------------------------------------------------------------- registry


def _iter_entry_points(group: str):
    eps = entry_points()
    if hasattr(eps, "select"):
        return eps.select(group=group)
    return eps.get(group, ())


def load_plugin_scorers() -> Dict[str, Any]:
    """Discover custom scorers registered under ``promptbench.scorers``."""
    plugins: Dict[str, Any] = {}
    for ep in _iter_entry_points(ENTRY_POINT_GROUP):
        if ep.name not in plugins:
            plugins[ep.name] = ep.load()
    return plugins


def _normalize_result(spec: str, result: Any) -> Tuple[bool, str]:
    if not isinstance(result, tuple) or len(result) != 2:
        raise TypeError(
            f"plugin scorer {spec!r} must return a (score_or_bool, detail) 2-tuple"
        )
    raw_score, detail = result
    if isinstance(raw_score, bool):
        passed = raw_score
    elif isinstance(raw_score, (int, float)):
        passed = float(raw_score) >= 1.0
    else:
        raise TypeError(
            f"plugin scorer {spec!r} score must be a bool or number, got {type(raw_score).__name__}"
        )
    return passed, "" if detail is None else str(detail)


def _adapt_plugin_scorer(
    spec: str,
    target: Any,
    arg: str,
) -> Callable[[Case, str], Tuple[bool, str]]:
    if not callable(target):
        raise TypeError(f"plugin scorer {spec!r} entry point is not callable")
    fn = target(arg) if arg else target
    if not callable(fn):
        raise TypeError(f"plugin scorer {spec!r} factory did not return a callable")

    def scorer(case: Case, response: str) -> Tuple[bool, str]:
        return _normalize_result(spec, fn(case, response))

    return scorer


def _parse_arg(spec: str) -> str:
    _, _, arg = spec.partition(":")
    return arg


def resolve_scorer(spec: str) -> Scorer:
    """Turn a suite reference like ``contains:refund`` into a :class:`Scorer`."""
    kind, _, arg = spec.partition(":")
    if kind == "contains" and arg:
        return Scorer(spec, _contains(arg))
    if kind == "not_contains" and arg:
        return Scorer(spec, _not_contains(arg))
    if kind == "exact" and arg:
        return Scorer(spec, _exact(arg))
    if kind == "regex" and arg:
        return Scorer(spec, _regex(arg))
    if kind == "not_regex" and arg:
        return Scorer(spec, _not_regex(arg))
    if kind == "json" and not arg:
        return Scorer(spec, _json)
    if kind == "json_key" and arg:
        return Scorer(spec, _json_key(arg))
    if kind == "max_length" and arg.isdigit():
        return Scorer(spec, _max_length(int(arg)))
    if kind == "min_length" and arg.isdigit():
        return Scorer(spec, _min_length(int(arg)))
    plugins = load_plugin_scorers()
    if kind in plugins:
        return Scorer(spec, _adapt_plugin_scorer(spec, plugins[kind], arg))
    raise ValueError(f"unknown scorer {spec!r}")


def score_case(case: Case, response: str) -> list:
    """Run all scorers of a case; returns a list of ``ScorerResult``-like
    dicts ``{"scorer": str, "passed": bool, "detail": str}``."""
    out = []
    for spec in case.scorers:
        scorer = resolve_scorer(spec)
        passed, detail = scorer.fn(case, response)
        out.append({"scorer": spec, "passed": passed, "detail": detail})
    return out