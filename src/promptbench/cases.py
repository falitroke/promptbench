"""Test cases and suites.

A suite is a JSON file describing prompts to run and how to score the
responses::

    {
      "name": "support-bot",
      "cases": [
        {
          "id": "refund-policy",
          "prompt": "What is your refund policy?",
          "scorers": ["contains:30 days", "max_length:600"],
          "tags": ["billing"]
        }
      ]
    }

Scorer references are strings like ``contains:foo`` resolved against the
registry in :mod:`promptbench.scorers`; ``python_fn:module.func`` also works
for custom callables.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List


@dataclass(frozen=True)
class Case:
    id: str
    prompt: str
    scorers: List[str] = field(default_factory=list)
    tags: List[str] = field(default_factory=list)
    metadata: Dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class Suite:
    name: str
    cases: List[Case]

    def filter_tags(self, tags: List[str]) -> "Suite":
        wanted = set(tags)
        kept = [c for c in self.cases if wanted & set(c.tags)]
        return Suite(name=self.name, cases=kept)


def load_suite(path: Path | str) -> Suite:
    p = Path(path)
    payload = json.loads(p.read_text(encoding="utf-8"))
    cases: List[Case] = []
    for entry in payload.get("cases", []):
        cases.append(
            Case(
                id=entry["id"],
                prompt=entry["prompt"],
                scorers=list(entry.get("scorers", [])),
                tags=list(entry.get("tags", [])),
                metadata=dict(entry.get("metadata", {})),
            )
        )
    if not cases:
        raise ValueError(f"suite {p.name} contains no cases")
    ids = [c.id for c in cases]
    if len(ids) != len(set(ids)):
        raise ValueError(f"duplicate case ids in {p.name}")
    return Suite(name=payload.get("name", p.stem), cases=cases)


def save_suite(suite: Suite, path: Path | str) -> None:
    payload = {
        "name": suite.name,
        "cases": [
            {
                "id": c.id,
                "prompt": c.prompt,
                "scorers": c.scorers,
                "tags": c.tags,
                "metadata": c.metadata,
            }
            for c in suite.cases
        ],
    }
    Path(path).write_text(json.dumps(payload, indent=2), encoding="utf-8")