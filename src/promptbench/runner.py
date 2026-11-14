"""Execution of suites against a model callable."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional

from .cases import Case, Suite
from .scorers import score_case

# A model is any callable: prompt string -> response string.
Model = Callable[[str], str]


@dataclass(frozen=True)
class CaseResult:
    case_id: str
    passed: bool
    scorer_results: List[dict]
    response: str
    latency_s: float
    tags: List[str] = field(default_factory=list)


@dataclass(frozen=True)
class EvalReport:
    suite_name: str
    results: List[CaseResult]

    @property
    def total(self) -> int:
        return len(self.results)

    @property
    def passed(self) -> int:
        return sum(1 for r in self.results if r.passed)

    @property
    def pass_rate(self) -> float:
        return self.passed / self.total if self.total else 0.0

    @property
    def total_latency_s(self) -> float:
        return sum(r.latency_s for r in self.results)

    def failures(self) -> List[CaseResult]:
        return [r for r in self.results if not r.passed]

    def by_tag(self) -> Dict[str, dict]:
        out: Dict[str, dict] = {}
        for r in self.results:
            for tag in r.tags or ["untagged"]:
                bucket = out.setdefault(
                    tag, {"total": 0, "passed": 0, "latency": 0.0}
                )
                bucket["total"] += 1
                bucket["passed"] += int(r.passed)
                bucket["latency"] += r.latency_s
        return out

    def to_json(self) -> str:
        return json.dumps(
            {
                "suite": self.suite_name,
                "total": self.total,
                "passed": self.passed,
                "pass_rate": round(self.pass_rate, 4),
                "results": [
                    {
                        "case_id": r.case_id,
                        "passed": r.passed,
                        "latency_s": round(r.latency_s, 4),
                        "tags": r.tags,
                        "scorers": r.scorer_results,
                        "response": r.response,
                    }
                    for r in self.results
                ],
            },
            indent=2,
        )


class Runner:
    """Runs a suite against a model, optionally caching responses."""

    def __init__(
        self,
        model: Model,
        cache_path: Optional[str] = None,
        repeat: int = 1,
    ) -> None:
        self.model = model
        self.repeat = max(1, repeat)
        self.cache_path = cache_path
        self._cache: Dict[str, str] = {}
        if cache_path:
            try:
                self._cache = json.loads(open(cache_path, encoding="utf-8").read())
            except (OSError, ValueError):
                self._cache = {}

    def _get_response(self, prompt: str) -> str:
        if prompt in self._cache:
            return self._cache[prompt]
        response = self.model(prompt)
        self._cache[prompt] = response
        return response

    def flush_cache(self) -> None:
        if self.cache_path:
            with open(self.cache_path, "w", encoding="utf-8") as fh:
                json.dump(self._cache, fh, indent=2)

    def run_case(self, case: Case) -> CaseResult:
        scorer_results: List[dict] = []
        latency = 0.0
        response = ""
        for attempt in range(self.repeat):
            start = time.perf_counter()
            response = self._get_response(case.prompt)
            latency += time.perf_counter() - start
            scorer_results.extend(score_case(case, response))
        passed = all(s["passed"] for s in scorer_results)
        return CaseResult(
            case_id=case.id,
            passed=passed,
            scorer_results=scorer_results,
            response=response,
            latency_s=latency,
            tags=list(case.tags),
        )

    def run(self, suite: Suite) -> EvalReport:
        results = [self.run_case(case) for case in suite.cases]
        report = EvalReport(suite_name=suite.name, results=results)
        self.flush_cache()
        return report