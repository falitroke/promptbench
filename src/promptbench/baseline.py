"""Baseline tracking: detect regressions between two evaluation reports."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import List

from .runner import EvalReport


@dataclass(frozen=True)
class Regression:
    case_id: str
    previous: str
    current: str

    def __str__(self) -> str:  # pragma: no cover - display helper
        return f"{self.case_id}: {self.previous} -> {self.current}"


@dataclass(frozen=True)
class Comparison:
    regressions: List[Regression]
    fixes: List[str]
    previous_rate: float
    current_rate: float

    @property
    def clean(self) -> bool:
        return not self.regressions


def report_to_state(report: EvalReport) -> dict:
    return {
        "suite": report.suite_name,
        "pass_rate": report.pass_rate,
        "cases": {r.case_id: r.passed for r in report.results},
    }


def state_to_json(state: dict, path: Path | str) -> None:
    Path(path).write_text(json.dumps(state, indent=2), encoding="utf-8")


def state_from_json(path: Path | str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def compare(previous: dict, current: dict) -> Comparison:
    """Compare two report states; regressions are cases that went pass->fail."""
    prev_cases = previous.get("cases", {})
    curr_cases = current.get("cases", {})
    regressions: List[Regression] = []
    fixes: List[str] = []
    for case_id, curr in curr_cases.items():
        if case_id not in prev_cases:
            continue
        prev = prev_cases[case_id]
        if prev and not curr:
            regressions.append(
                Regression(case_id=case_id, previous="pass", current="fail")
            )
        elif not prev and curr:
            fixes.append(case_id)
    return Comparison(
        regressions=regressions,
        fixes=fixes,
        previous_rate=float(previous.get("pass_rate", 0.0)),
        current_rate=float(current.get("pass_rate", 0.0)),
    )