# PromptBench

[![CI](https://github.com/falitroke/promptbench/actions/workflows/ci.yml/badge.svg)](https://github.com/falitroke/promptbench/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/falit-promptbench)](https://pypi.org/project/falit-promptbench/)
[![Downloads](https://img.shields.io/pypi/dm/falit-promptbench)](https://pypi.org/project/falit-promptbench/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

**Evaluate LLM prompts against JSON test suites with deterministic scorers
and regression tracking — no API required to get started.**

PromptBench treats prompt engineering like software engineering: you write a
suite of cases, pick scorers, and every run produces a pass/fail report you
can diff against a saved baseline. CI-friendly: it exits non-zero on
regressions.

```
$ promptbench run suite.json --model mock --baseline base.json
[PASS] refund-window (1.2 ms)
[PASS] order-json (0.9 ms)
[FAIL] tone-check (1.1 ms)
       - not_contains:sorry — unexpectedly contains 'sorry'

cli-demo: 2/3 passed (67%)
baseline comparison: pass rate 100% -> 67%
  REGRESSION tone-check: pass -> fail
```

## Why PromptBench?

- **Deterministic scorers** — `contains`, `regex`, `json`, `max_length`
  and friends. No LLM-as-judge flake in your CI.
- **Baselines & regressions** — save a baseline, re-run later, and cases
  that flipped from pass to fail are reported explicitly.
- **Model-agnostic** — a model is just `Callable[[str], str]`. Built-ins
  (`echo`, `upper`, `mock`) let you develop suites offline; wire in any
  provider with a few lines.
- **Response caching** — `--cache` avoids re-calling the API during
  iterative scorer tuning.

## Install

```bash
pip install falit-promptbench
```

## Writing a suite

```json
{
  "name": "support-bot",
  "cases": [
    {
      "id": "refund-policy",
      "prompt": "What is your refund policy?",
      "scorers": ["contains:30 days", "max_length:600"],
      "tags": ["billing"]
    },
    {
      "id": "order-status-json",
      "prompt": "Check order 12345",
      "scorers": ["json", "json_key:status"],
      "tags": ["orders"]
    }
  ]
}
```

Available scorers: `contains:<text>`, `not_contains:<text>`, `exact:<text>`,
`regex:<pattern>`, `not_regex:<pattern>`, `json`, `json_key:<key>`,
`max_length:<n>`, `min_length:<n>`.

Need your own? Register a custom scorer through the `promptbench.scorers`
entry point group and reference it by name in any suite — no patching
required. Parameterised scorers work too: `my_scorer:arg` calls your entry
point as `factory(arg)`.

## Usage

```bash
# run against a built-in model (no API key needed)
promptbench run suite.json --model mock

# tag filtering, repeats, JSON report
promptbench run suite.json --tag billing --repeat 3 --json report.json

# save a baseline, then detect regressions in CI
promptbench baseline suite.json --model mock --out base.json
promptbench run suite.json --model mock --baseline base.json   # exits 1 on regression
```

### Bringing your own model

```python
from promptbench import Runner, load_suite

def my_model(prompt: str) -> str:
    return openai_call(prompt)  # anything returning a string

report = Runner(my_model).run(load_suite("suite.json"))
print(f"{report.passed}/{report.total} passed")
```

## Exit codes

- `0` — all cases passed, no regressions
- `1` — failures or regressions
- `2` — usage error (missing suite, bad baseline, unknown model)

## Why this exists

Prompts in production tools drift the same way code does — someone tweaks a
wording, and two weeks later the output quality is silently worse. Code gets
tests; prompts got nothing. This is the tooling I wished we had: deterministic
scorers, a recorded baseline, and a regression diff you can wire into CI
without burning API tokens on every commit.

## Installation

```bash
pip install falit-promptbench
```

Then run a suite offline:

```bash
promptbench run examples/support-bot.json --model echo
```

## About

Maintained by Rafael Fuentes — infrastructure and security engineer with 21+
years in critical systems.

- Blog: https://falifuentes.com
- LinkedIn: https://linkedin.com/in/rafaelfuente

## License

MIT