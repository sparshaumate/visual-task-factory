"""Independent validation of task packages.

The reference answer is NOT trusted just because the generator wrote it. Each task is
checked by code that never sees the model under test:

  C1 schema      all package files present and well-formed
  C2 no_leak     instruction text does not reveal any plotted value
  C3 recompute   answer re-derived from data.json by a *separate* implementation
  C4 pixels      bar values measured from image.png pixels alone (colour segmentation +
                 axis calibration) match data.json after snapping to the 5-unit lattice
  C5 end_to_end  answer re-derived from the PIXEL-measured values equals the reference
  C6 margins     values distinct; count_above threshold >= 5 units from every bar
  C7 text        every category name (and printed value label) claimed by data.json is
                 re-rendered in isolation and must match the ink in the image at that spot,
                 i.e. each bar really carries the label the answer logic assumes

C4/C5 are what establish "sufficient image evidence": the answer is recoverable from
the picture alone, independently of how the generator produced it.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.transforms import IdentityTransform  # noqa: E402
from PIL import Image  # noqa: E402

LATTICE = 5


# ------------------------------------------------------------ independent answer logic
def derive_answer(qtype: str, params: dict, values_by_label: dict[str, float]) -> dict:
    """Second implementation (ranking-based) of the answer logic used by the generator."""
    ranked = sorted(values_by_label.items(), key=lambda kv: kv[1], reverse=True)
    if qtype == "max_label":
        return {"label": ranked[0][0]}
    if qtype == "min_label":
        return {"label": ranked[-1][0]}
    if qtype == "max_margin":
        return {"label": ranked[0][0], "value": ranked[0][1] - ranked[1][1]}
    if qtype == "diff_two":
        return {"value": values_by_label[params["a"]] - values_by_label[params["b"]]}
    if qtype == "sum_two":
        return {"value": values_by_label[params["a"]] + values_by_label[params["b"]]}
    if qtype == "count_above":
        return {"value": len([1 for _, v in ranked if v > params["threshold"]])}
    if qtype == "rank_k":
        return {"label": ranked[params["k"] - 1][0]}
    raise ValueError(f"unknown question type {qtype}")


def answers_equal(a: dict, b: dict, tol: float = 1e-6) -> bool:
    if set(a) != set(b):
        return False
    for k in a:
        if k == "label":
            if str(a[k]).strip().casefold() != str(b[k]).strip().casefold():
                return False
        elif abs(float(a[k]) - float(b[k])) > tol:
            return False
    return True


# ------------------------------------------------------------------ pixel measurement
def _hex_to_rgb(h: str) -> np.ndarray:
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], dtype=float)


def measure_values(img: np.ndarray, meta: dict) -> list[float]:
    """Measure each bar's value from raw pixels. Uses only geometry + axis range from meta."""
    color = _hex_to_rgb(meta["bar_color"])
    dist = np.sqrt(((img[..., :3].astype(float) - color) ** 2).sum(axis=2))
    mask = dist < 40
    lo, hi = meta["axis_lo"], meta["axis_hi"]
    out = []
    if meta["orientation"] == "v":
        top, bottom = meta["axes_top"], meta["axes_bottom"]
        r0, r1 = int(np.floor(top)), int(np.ceil(bottom))
        for c in meta["centers"]:
            col = mask[r0:r1, int(round(c))]
            ys = np.where(col)[0]
            if ys.size == 0:
                out.append(float("nan"))
                continue
            edge = r0 + ys.min()  # first fully-coloured row = top edge of the bar
            out.append(hi - (edge - top) / (bottom - top) * (hi - lo))
    else:
        left, right = meta["axes_left"], meta["axes_right"]
        c0, c1 = int(np.floor(left)), int(np.ceil(right))
        for c in meta["centers"]:
            row = mask[int(round(c)), c0:c1]
            xs = np.where(row)[0]
            if xs.size == 0:
                out.append(float("nan"))
                continue
            edge = c0 + xs.max() + 1  # right edge of the bar
            out.append(lo + (edge - left) / (right - left) * (hi - lo))
    return out


# category names must match almost pixel-exactly; printed value labels (short digit strings, where a
# wrong digit changes ~half the ink) tolerate one row of anti-aliasing noise
TEXT_DICE_MIN = {"category": 0.97, "value": 0.88}


def _ink_mask(rgb: np.ndarray) -> np.ndarray:
    """Dark AND unsaturated pixels = text ink. Bars are saturated, gridlines are light,
    so neither pollutes the mask (anti-aliased text is pure gray)."""
    rgb = rgb.astype(float)
    chroma = rgb.max(axis=2) - rgb.min(axis=2)
    return (rgb.mean(axis=2) < 160) & (chroma <= 35)


def check_texts(img: np.ndarray, meta: dict, data: dict) -> tuple[bool, str]:
    """Re-render claimed text and compare with the image at each text's bounding box."""
    h, w = img.shape[:2]
    fig = plt.figure(figsize=(w / 100, h / 100), dpi=100)
    claimed = []
    for t in meta["texts"]:
        s = data["categories"][t["index"]] if t["kind"] == "category" else str(data["values"][t["index"]])
        fig.text(t["anchor_display"][0], t["anchor_display"][1], s, ha=t["ha"], va=t["va"],
                 rotation=t["rotation"], rotation_mode=t["rotation_mode"], fontsize=t["fontsize"],
                 color="black", transform=IdentityTransform())
        claimed.append(t)
    fig.canvas.draw()
    ref_mask = _ink_mask(np.asarray(fig.canvas.buffer_rgba())[..., :3])
    plt.close(fig)
    img_mask = _ink_mask(img[..., :3])
    worst, worst_by_kind, bad = 1.0, {"category": 1.0, "value": 1.0}, []
    for t in claimed:
        x0, y0, x1, y1 = t["bbox"]
        pad = 2
        xa, xb = max(0, int(x0) - pad), min(w, int(np.ceil(x1)) + pad)
        ya, yb = max(0, int(y0) - pad), min(h, int(np.ceil(y1)) + pad)
        a, b = ref_mask[ya:yb, xa:xb], img_mask[ya:yb, xa:xb]
        denom = a.sum() + b.sum()
        dice = 1.0 if denom == 0 else 2.0 * (a & b).sum() / denom
        worst = min(worst, dice)
        worst_by_kind[t["kind"]] = min(worst_by_kind[t["kind"]], dice)
        if dice < TEXT_DICE_MIN[t["kind"]]:
            bad.append(f"{t['kind']}#{t['index']}:{dice:.2f}")
    return (not bad), (f"min_dice_category={worst_by_kind['category']:.3f} "
                       f"min_dice_value={worst_by_kind['value']:.3f}" + (f" bad={bad}" if bad else ""))


def snap(v: float) -> float:
    return round(v / LATTICE) * LATTICE


# ------------------------------------------------------------------------ validation
def validate_task(instruction: str, ref: dict, data: dict, meta: dict, img: np.ndarray,
                  task: dict | None = None) -> dict:
    """Pure function over in-memory objects (so mutation tests can tamper with them)."""
    checks: dict[str, dict] = {}

    def rec(name: str, ok: bool, detail: str = ""):
        checks[name] = {"ok": bool(ok), "detail": detail}

    cats, vals = data["categories"], data["values"]
    by_label = dict(zip(cats, vals))

    # C1 schema
    ok = (len(cats) == len(vals) == len(meta["centers"]) and "answer" in ref and "type" in ref
          and instruction.strip() != "" and img.ndim == 3)
    rec("C1_schema", ok)

    # C2 no leakage of plotted values into the question text
    allowed = {int(v) for v in re.findall(r"\d+", json.dumps(ref.get("params", {})))}
    nums = {int(x) for x in re.findall(r"(?<![\w.])\d+(?![\w.])", instruction.split("**Answer format")[0])}
    leaked = (nums - allowed) & {int(v) for v in vals}
    rec("C2_no_leak", not leaked, f"leaked={sorted(leaked)}" if leaked else "")

    # C3 recompute answer from the data
    try:
        derived = derive_answer(ref["type"], ref.get("params", {}), by_label)
        rec("C3_recompute", answers_equal(derived, ref["answer"]), f"derived={derived} ref={ref['answer']}")
    except Exception as e:  # noqa: BLE001
        rec("C3_recompute", False, f"error: {e}")

    # C4 pixel measurement == data
    measured = measure_values(img, meta)
    snapped = [snap(m) if not np.isnan(m) else float("nan") for m in measured]
    err = [abs(m - v) for m, v in zip(measured, vals) if not np.isnan(m)]
    c4 = all(not np.isnan(m) for m in measured) and all(s == v for s, v in zip(snapped, vals))
    rec("C4_pixels", c4, f"max_abs_err={max(err):.2f}" if err else "no bars detected")

    # C5 answer derived from pixels only
    try:
        px_by_label = dict(zip(cats, snapped))
        derived_px = derive_answer(ref["type"], ref.get("params", {}), px_by_label)
        rec("C5_end_to_end", answers_equal(derived_px, ref["answer"]), f"from_pixels={derived_px}")
    except Exception as e:  # noqa: BLE001
        rec("C5_end_to_end", False, f"error: {e}")

    # C6 margins
    distinct = len(set(vals)) == len(vals)
    thr = ref.get("params", {}).get("threshold")
    thr_ok = True if thr is None else all(abs(v - thr) >= LATTICE for v in vals)
    rec("C6_margins", distinct and thr_ok)

    # C7 labels in the picture match the labels the answer logic uses
    try:
        ok7, d7 = check_texts(img, meta, data)
        rec("C7_text", ok7, d7)
    except Exception as e:  # noqa: BLE001
        rec("C7_text", False, f"error: {e}")

    return {"ok": all(c["ok"] for c in checks.values()), "checks": checks,
            "max_pixel_error": float(max(err)) if err else None}


def load_task(task_dir: Path) -> dict:
    task_dir = Path(task_dir)
    return dict(
        instruction=(task_dir / "instruction.md").read_text(encoding="utf-8"),
        ref=json.loads((task_dir / "reference" / "answer.json").read_text()),
        data=json.loads((task_dir / "reference" / "data.json").read_text()),
        meta=json.loads((task_dir / "reference" / "render_meta.json").read_text()),
        img=np.array(Image.open(task_dir / "image.png").convert("RGB")),
        task=json.loads((task_dir / "task.json").read_text()),
    )


def validate_dir(tasks_dir: Path, report_path: Path | None = None) -> dict:
    tasks_dir = Path(tasks_dir)
    results = {}
    for d in sorted(p for p in tasks_dir.iterdir() if (p / "task.json").exists()):
        t = load_task(d)
        results[d.name] = validate_task(t["instruction"], t["ref"], t["data"], t["meta"], t["img"], t["task"])
    passed = sum(1 for r in results.values() if r["ok"])
    per_check = {}
    for r in results.values():
        for name, c in r["checks"].items():
            per_check.setdefault(name, [0, 0])
            per_check[name][0] += int(c["ok"])
            per_check[name][1] += 1
    summary = dict(total=len(results), passed=passed, failed=len(results) - passed,
                   per_check={k: f"{a}/{b}" for k, (a, b) in per_check.items()},
                   max_pixel_error_units=max((r["max_pixel_error"] or 0) for r in results.values()) if results else None)
    report = dict(summary=summary, tasks=results)
    if report_path:
        Path(report_path).parent.mkdir(parents=True, exist_ok=True)
        Path(report_path).write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report
