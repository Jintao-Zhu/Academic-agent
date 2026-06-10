#!/usr/bin/env python3
"""对比两次 eval JSON 报告，输出关键指标变化。"""
import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict


KEY_METRICS = [
    "system_overall_score",
    "avg_extraction_score",
    "avg_rag_score",
    "avg_gap_score",
]


def _load(path: str) -> Dict[str, Any]:
    report_path = Path(path)
    if not report_path.exists():
        raise FileNotFoundError(path)
    with report_path.open("r", encoding="utf-8") as f:
        return json.load(f)


def _summary(report: Dict[str, Any]) -> Dict[str, float]:
    raw = report.get("summary", {})
    return {
        key: float(raw.get(key, 0.0) or 0.0)
        for key in KEY_METRICS
    }


def _fmt(value: float) -> str:
    return f"{value * 100:.2f}%"


def compare_reports(base_path: str, current_path: str, fail_on_regression: float | None = None) -> int:
    base = _load(base_path)
    current = _load(current_path)
    base_summary = _summary(base)
    current_summary = _summary(current)

    print("Eval Report Diff")
    print("=" * 72)
    print(f"Base:    {base_path}")
    print(f"Current: {current_path}")
    print("-" * 72)
    print(f"{'Metric':<28} {'Base':>12} {'Current':>12} {'Delta':>12}")
    print("-" * 72)

    regressions = []
    for key in KEY_METRICS:
        old = base_summary[key]
        new = current_summary[key]
        delta = new - old
        sign = "+" if delta >= 0 else ""
        print(f"{key:<28} {_fmt(old):>12} {_fmt(new):>12} {sign}{delta * 100:>11.2f}pp")
        if fail_on_regression is not None and delta < -fail_on_regression:
            regressions.append((key, old, new, delta))

    base_errors = len(base.get("error_log", []) or [])
    current_errors = len(current.get("error_log", []) or [])
    print("-" * 72)
    print(f"Errors: {base_errors} -> {current_errors} ({current_errors - base_errors:+d})")

    if regressions:
        print("\nRegression gate failed:")
        for key, old, new, delta in regressions:
            print(f"- {key}: {_fmt(old)} -> {_fmt(new)} ({delta * 100:.2f}pp)")
        return 2
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare two eval JSON reports")
    parser.add_argument("base_report")
    parser.add_argument("current_report")
    parser.add_argument(
        "--fail-on-regression",
        type=float,
        default=None,
        help="如果任一关键指标下降超过该比例则返回 2，例如 0.05 表示 5 个百分点",
    )
    args = parser.parse_args()

    try:
        exit_code = compare_reports(args.base_report, args.current_report, args.fail_on_regression)
    except Exception as exc:
        print(f"compare failed: {exc}", file=sys.stderr)
        exit_code = 1
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
