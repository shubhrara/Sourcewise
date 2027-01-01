"""Check the Python engines against hand-worked answers. No AI model is used.

Usage, from the repo root:
    python -m evals.run_offline
"""

from __future__ import annotations

from collections import Counter

from evals.common import load_cases, mismatches, run_engine


def main() -> int:
    passed: Counter[str] = Counter()
    total: Counter[str] = Counter()
    for case in load_cases():
        total[case["workflow"]] += 1
        problems = mismatches(run_engine(case), case["expected"])
        if problems:
            print(f"FAIL {case['id']}: {case['why']}")
            for problem in problems:
                print(f"     {problem}")
        else:
            passed[case["workflow"]] += 1

    for workflow, count in total.items():
        print(f"{workflow:<28} {passed[workflow]}/{count}")
    print(f"{'total':<28} {passed.total()}/{total.total()}")
    return 0 if passed.total() == total.total() > 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
