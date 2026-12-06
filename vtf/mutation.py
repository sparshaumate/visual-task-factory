"""Mutation testing for the validator.

We deliberately break otherwise-valid tasks and require the validator to reject every
mutant. A mutant that survives means the validator has a blind spot.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

from .validate import load_task, validate_task


def _mut_label_swap(t, others):
    if "label" not in t["ref"]["answer"]:
        return None
    m = copy.deepcopy(t)
    wrong = [c for c in m["data"]["categories"] if c != m["ref"]["answer"]["label"]]
    m["ref"]["answer"]["label"] = wrong[0]
    return m


def _mut_value_shift(t, others):
    if "value" not in t["ref"]["answer"]:
        return None
    m = copy.deepcopy(t)
    m["ref"]["answer"]["value"] += 5
    return m


def _mut_data_corrupt(t, others):
    m = copy.deepcopy(t)
    m["data"]["values"][0] += 10  # picture unchanged -> data no longer matches the pixels
    return m


def _mut_category_swap(t, others):
    m = copy.deepcopy(t)
    c = m["data"]["categories"]
    c[0], c[1] = c[1], c[0]  # labels attached to the wrong bars
    return m


def _mut_image_swap(t, others):
    if not others:
        return None
    m = copy.deepcopy(t)
    m["img"] = others[0]["img"]  # a different task's picture
    m["meta"] = t["meta"]
    return m


MUTATIONS = {
    "label_swap": _mut_label_swap,
    "value_shift": _mut_value_shift,
    "data_corrupt": _mut_data_corrupt,
    "category_swap": _mut_category_swap,
    "image_swap": _mut_image_swap,
}


def run_mutation_tests(tasks_dir: Path, report_path: Path | None = None, limit: int | None = None) -> dict:
    dirs = sorted(p for p in Path(tasks_dir).iterdir() if (p / "task.json").exists())
    if limit:
        dirs = dirs[:limit]
    loaded = [load_task(d) for d in dirs]
    stats = {k: {"generated": 0, "killed": 0, "survivors": []} for k in MUTATIONS}
    for i, t in enumerate(loaded):
        # baseline must be valid, otherwise "killed" would be meaningless
        base = validate_task(t["instruction"], t["ref"], t["data"], t["meta"], t["img"], t["task"])
        assert base["ok"], f"baseline task {dirs[i].name} is invalid; run `validate` first"
        others = [x for j, x in enumerate(loaded) if j != i and x["img"].shape == t["img"].shape]
        # use a task whose picture differs from this one
        others = [x for x in others if x["data"]["values"] != t["data"]["values"]
                  or x["data"]["categories"] != t["data"]["categories"]]
        for name, fn in MUTATIONS.items():
            m = fn(t, others)
            if m is None:
                continue
            stats[name]["generated"] += 1
            res = validate_task(m["instruction"], m["ref"], m["data"], m["meta"], m["img"], m["task"])
            if not res["ok"]:
                stats[name]["killed"] += 1
            else:
                stats[name]["survivors"].append(dirs[i].name)
    gen = sum(s["generated"] for s in stats.values())
    killed = sum(s["killed"] for s in stats.values())
    report = dict(mutants_generated=gen, mutants_killed=killed,
                  mutation_score=round(killed / gen, 4) if gen else None, by_mutation=stats)
    if report_path:
        Path(report_path).parent.mkdir(parents=True, exist_ok=True)
        Path(report_path).write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report
