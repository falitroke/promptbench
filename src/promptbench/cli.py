"""Command line interface for PromptBench."""

from __future__ import annotations

import argparse
import sys
from typing import List, Optional

from . import __version__
from .baseline import compare, report_to_state, state_from_json, state_to_json
from .cases import load_suite
from .runner import Runner

MODELS = ("echo", "upper", "mock")


def _mock_model(prompt: str) -> str:
    """Deterministic fake model so demos and tests need no API key."""
    words = set(prompt.lower().replace("?", " ").split())
    if words & {"status", "order", "tracking"}:
        return '{"status": "ok", "order_id": 12345, "eta": "3-5 days"}'
    if words & {"refund", "returns", "policy"}:
        return "The refund policy allows returns within 30 days of purchase."
    if words & {"cost", "price", "pricing", "plan"}:
        return "The premium plan is $49 per month and includes every feature."
    if words & {"hi", "hello", "hey"}:
        return "Hello! Thanks for reaching out. How can I help you today?"
    # fall back to rotating canned responses derived from the prompt hash
    variants = [
        "You can reach support at help@example.com. It usually takes 30 days.",
        "Short answer: yes, and help is one click away.",
    ]
    return variants[sum(prompt.encode("utf-8")) % len(variants)]


def _build_model(name: str):
    if name == "echo":
        return lambda prompt: prompt
    if name == "upper":
        return lambda prompt: prompt.upper()
    if name == "mock":
        return _mock_model
    raise SystemExit(
        f"promptbench: unknown model {name!r}; built-ins: {', '.join(MODELS)} "
        "(or pass a python module path callable via --model-script)"
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="promptbench",
        description="Evaluate LLM prompts against JSON test suites.",
        epilog=(
            "examples:\n"
            "  promptbench run suite.json --model mock\n"
            "  promptbench run suite.json --model mock --baseline base.json\n"
            "  promptbench baseline suite.json --out base.json --model mock\n"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="run a suite")
    run.add_argument("suite", help="suite JSON file")
    run.add_argument("--model", default="mock", help=f"built-in model: {', '.join(MODELS)}")
    run.add_argument("--tag", action="append", dest="tags", help="only run cases with tag")
    run.add_argument("--repeat", type=int, default=1, help="repeat each case N times")
    run.add_argument("--cache", help="JSON file caching prompt->response pairs")
    run.add_argument("--json", metavar="PATH", help="write full report to file")
    run.add_argument("--baseline", metavar="PATH", help="compare against a saved baseline")

    base = sub.add_parser("baseline", help="save current results as a baseline")
    base.add_argument("suite", help="suite JSON file")
    base.add_argument("--out", required=True, help="baseline JSON file")
    base.add_argument("--model", default="mock")
    base.add_argument("--cache", help="JSON file caching prompt->response pairs")

    parser.add_argument("--version", action="version", version=f"promptbench {__version__}")
    return parser


def cmd_run(args) -> int:
    try:
        suite = load_suite(args.suite)
    except (OSError, ValueError) as exc:
        print(f"promptbench: {exc}", file=sys.stderr)
        return 2
    if args.tags:
        suite = suite.filter_tags(args.tags)
        if not suite.cases:
            print(f"promptbench: no cases match tags {args.tags}", file=sys.stderr)
            return 2

    model = _build_model(args.model)
    runner = Runner(model, cache_path=args.cache, repeat=args.repeat)
    report = runner.run(suite)

    for r in report.results:
        mark = "PASS" if r.passed else "FAIL"
        print(f"[{mark}] {r.case_id} ({r.latency_s * 1000:.1f} ms)")
        if not r.passed:
            for s in r.scorer_results:
                if not s["passed"]:
                    print(f"       - {s['scorer']}: {s['detail']}")

    print(
        f"\n{report.suite_name}: {report.passed}/{report.total} passed "
        f"({report.pass_rate:.0%})"
    )

    if args.json:
        from pathlib import Path

        Path(args.json).write_text(report.to_json(), encoding="utf-8")

    exit_code = 0 if report.passed == report.total else 1

    if args.baseline:
        try:
            previous = state_from_json(args.baseline)
        except (OSError, ValueError) as exc:
            print(f"promptbench: cannot read baseline: {exc}", file=sys.stderr)
            return 2
        result = compare(previous, report_to_state(report))
        print(
            f"baseline comparison: pass rate {result.previous_rate:.0%} -> "
            f"{result.current_rate:.0%}"
        )
        for regression in result.regressions:
            print(f"  REGRESSION {regression}")
        for fix in result.fixes:
            print(f"  fixed: {fix}")
        if not result.clean:
            exit_code = 1

    return exit_code


def cmd_baseline(args) -> int:
    try:
        suite = load_suite(args.suite)
    except (OSError, ValueError) as exc:
        print(f"promptbench: {exc}", file=sys.stderr)
        return 2
    model = _build_model(args.model)
    runner = Runner(model, cache_path=args.cache)
    report = runner.run(suite)
    state_to_json(report_to_state(report), args.out)
    print(f"baseline saved to {args.out} ({report.passed}/{report.total} passed)")
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return {"run": cmd_run, "baseline": cmd_baseline}[args.command](args)


if __name__ == "__main__":
    sys.exit(main())