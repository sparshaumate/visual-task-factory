"""CLI:  python -m vtf {generate,validate,mutate,evaluate} ..."""
import argparse
import json
from pathlib import Path

from .evaluate import DEFAULT_MODEL, evaluate
from .generate import generate_tasks
from .mutation import run_mutation_tests
from .validate import validate_dir


def main():
    p = argparse.ArgumentParser(prog="vtf")
    sub = p.add_subparsers(dest="cmd", required=True)

    g = sub.add_parser("generate", help="generate task packages")
    g.add_argument("--n", type=int, default=60)
    g.add_argument("--seed", type=int, default=7)
    g.add_argument("--out", default="tasks")

    v = sub.add_parser("validate", help="independently validate task packages")
    v.add_argument("--tasks", default="tasks")
    v.add_argument("--report", default="results/validation_report.json")

    m = sub.add_parser("mutate", help="mutation-test the validator")
    m.add_argument("--tasks", default="tasks")
    m.add_argument("--report", default="results/mutation_report.json")

    e = sub.add_parser("evaluate", help="run a model on the tasks and report findings")
    e.add_argument("--tasks", default="tasks")
    e.add_argument("--provider", choices=["anthropic", "openai", "file", "oracle", "nop"], default="anthropic")
    e.add_argument("--model", default=DEFAULT_MODEL)
    e.add_argument("--out", default=None)
    e.add_argument("--workers", type=int, default=4)
    e.add_argument("--limit", type=int, default=None)
    e.add_argument("--answers", default=None, help="JSON {task_id: reply} for --provider file")

    a = p.parse_args()
    if a.cmd == "generate":
        dirs = generate_tasks(a.n, a.seed, Path(a.out))
        print(f"generated {len(dirs)} tasks in {a.out}/")
    elif a.cmd == "validate":
        r = validate_dir(Path(a.tasks), Path(a.report))
        print(json.dumps(r["summary"], indent=2))
        raise SystemExit(0 if r["summary"]["failed"] == 0 else 1)
    elif a.cmd == "mutate":
        r = run_mutation_tests(Path(a.tasks), Path(a.report))
        print(f"mutants: {r['mutants_generated']}  killed: {r['mutants_killed']}  score: {r['mutation_score']}")
        for k, s in r["by_mutation"].items():
            print(f"  {k:14s} {s['killed']}/{s['generated']}")
        raise SystemExit(0 if r["mutation_score"] == 1.0 else 1)
    elif a.cmd == "evaluate":
        out = a.out or f"results/eval_{a.provider}" + (f"_{a.model}" if a.provider in ("anthropic", "openai") else "")
        s = evaluate(Path(a.tasks), Path(out), a.provider, a.model, a.workers, a.limit,
                     Path(a.answers) if a.answers else None)
        print(f"{a.provider}: {s['correct']}/{s['tasks']} = {s['accuracy']:.1%}  -> {out}/REPORT.md")
        if s["api_errors"]:
            print(f"\n!! {s['api_errors']} of {s['tasks']} calls FAILED - this score is NOT a real result.")
            print("First error:", s["first_api_error"])
            raise SystemExit(2)


if __name__ == "__main__":
    main()
