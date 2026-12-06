"""Task generator: synthetic business bar charts + questions + reference answers.

Image family : bar charts (vertical / horizontal, optional truncated axis)
Application  : reading operational / business dashboards (sales, support, ER waits...)

Every chart is rendered from data we control, so the reference answer is known
by construction. All values are multiples of 5 and all values inside one chart are
distinct, which makes every ranking unambiguous and keeps the image evidence
sufficient (see validate.py for the independent pixel-level check).
"""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

import matplotlib
import matplotlib.ticker

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

DPI = 100
FIG_W, FIG_H = 9.0, 5.6  # -> 900 x 560 px
BAR_COLORS = ["#1f77b4", "#d62728", "#2ca02c", "#ff7f0e", "#9467bd", "#17becf", "#8c564b"]

DOMAINS = [
    dict(key="regional_sales", title="Q3 Units Sold by Region", axis="Units sold (thousands)",
         cats=["North", "South", "East", "West", "Central", "Coastal", "Northeast", "Southwest",
               "Midwest", "Pacific", "Mountain", "Delta"]),
    dict(key="support_tickets", title="Open Support Tickets by Team", axis="Open tickets",
         cats=["Billing", "Login", "Mobile", "API", "Shipping", "Refunds", "Onboarding",
               "Security", "Search", "Reports", "Integrations", "Privacy"]),
    dict(key="er_wait", title="Average ER Wait by Hospital", axis="Wait time (minutes)",
         cats=["Alder", "Birchwood", "Cedar", "Dunmore", "Elmhurst", "Fairview", "Glenside",
               "Hillcrest", "Ivybridge", "Juniper", "Kingsley", "Lakeview"]),
    dict(key="energy_use", title="Weekly Energy Use by Plant", axis="Energy (MWh)",
         cats=["Plant A", "Plant B", "Plant C", "Plant D", "Plant E", "Plant F", "Plant G",
               "Plant H", "Plant J", "Plant K", "Plant L", "Plant M"]),
    dict(key="defects", title="Defects per Production Line", axis="Defects per 1,000 units",
         cats=["Line 1", "Line 2", "Line 3", "Line 4", "Line 5", "Line 6", "Line 7",
               "Line 8", "Line 9", "Line 10", "Line 11", "Line 12"]),
]

DIFFICULTY = {
    "easy":   dict(n=(4, 5),  labels=True,  minor_grid=True,  p_trunc=0.0, orient=["v"],      p_rot=0.0),
    "medium": dict(n=(6, 8),  labels=False, minor_grid=True,  p_trunc=0.3, orient=["v", "h"], p_rot=0.3),
    "hard":   dict(n=(9, 12), labels=False, minor_grid=False, p_trunc=0.6, orient=["v", "h"], p_rot=0.6),
}

QTYPES_BY_DIFF = {
    "easy":   ["max_label", "min_label", "diff_two"],
    "medium": ["max_label", "min_label", "diff_two", "max_margin", "count_above", "rank_k"],
    "hard":   ["max_margin", "diff_two", "count_above", "rank_k", "sum_two", "min_label"],
}


# ----------------------------------------------------------------- data + questions
def sample_spec(rng: random.Random, difficulty: str) -> dict:
    cfg = DIFFICULTY[difficulty]
    dom = rng.choice(DOMAINS)
    n = rng.randint(*cfg["n"])
    truncated = rng.random() < cfg["p_trunc"]
    lo_val = 30 if truncated else 10
    values = rng.sample(range(lo_val, 101, 5), n)  # distinct multiples of 5
    cats = rng.sample(dom["cats"], n) if dom["key"] not in ("energy_use", "defects") else dom["cats"][:n]
    if dom["key"] in ("energy_use", "defects") and rng.random() < 0.5:
        rng.shuffle(cats)
    axis_lo = max(0, ((min(values) - 10) // 10) * 10) if truncated else 0
    axis_hi = int(math.ceil((max(values) + 10) / 10) * 10)
    return dict(
        domain=dom["key"], title=dom["title"], axis_title=dom["axis"],
        categories=cats, values=values, difficulty=difficulty,
        orientation=rng.choice(cfg["orient"]), show_labels=cfg["labels"],
        minor_grid=cfg["minor_grid"], truncated=axis_lo > 0, axis_lo=axis_lo, axis_hi=axis_hi,
        rotate_labels=rng.random() < cfg["p_rot"], bar_color=rng.choice(BAR_COLORS),
    )


def make_question(rng: random.Random, spec: dict, qtype: str) -> dict:
    cats, vals = spec["categories"], spec["values"]
    n = len(cats)
    order = sorted(range(n), key=lambda i: -vals[i])  # indices, highest first
    q = dict(type=qtype, params={})
    if qtype == "max_label":
        q["text"] = "Which category has the highest value?"
        q["answer"] = {"label": cats[order[0]]}
    elif qtype == "min_label":
        q["text"] = "Which category has the lowest value?"
        q["answer"] = {"label": cats[order[-1]]}
    elif qtype == "max_margin":
        q["text"] = ("Which category has the highest value, and by how much does it exceed "
                     "the second-highest category?")
        q["answer"] = {"label": cats[order[0]], "value": vals[order[0]] - vals[order[1]]}
    elif qtype == "diff_two":
        i, j = rng.sample(range(n), 2)
        if vals[i] < vals[j]:
            i, j = j, i
        q["params"] = {"a": cats[i], "b": cats[j]}
        q["text"] = f"How much higher is the value for {cats[i]} than the value for {cats[j]}?"
        q["answer"] = {"value": vals[i] - vals[j]}
    elif qtype == "sum_two":
        i, j = rng.sample(range(n), 2)
        q["params"] = {"a": cats[i], "b": cats[j]}
        q["text"] = f"What is the combined value of {cats[i]} and {cats[j]}?"
        q["answer"] = {"value": vals[i] + vals[j]}
    elif qtype == "count_above":
        # threshold = multiple of 5 that no bar sits exactly on (so every bar is >=5 units away);
        # prefer round multiples of 10 because they land on a labelled gridline
        grid = range(spec["axis_lo"] + 5, spec["axis_hi"], 5)
        cands = [t for t in grid if t not in vals]
        round10 = [t for t in cands if t % 10 == 0]
        t = rng.choice(round10 or cands)
        q["params"] = {"threshold": t}
        q["text"] = f"How many categories have a value above {t}?"
        q["answer"] = {"value": sum(1 for v in vals if v > t)}
    elif qtype == "rank_k":
        k = rng.choice([2, 3])
        q["params"] = {"k": k}
        word = {2: "second", 3: "third"}[k]
        q["text"] = f"Which category has the {word}-highest value?"
        q["answer"] = {"label": cats[order[k - 1]]}
    else:
        raise ValueError(qtype)
    q["tolerance"] = 0.0 if spec["show_labels"] else 2.0  # values are multiples of 5 -> effectively exact
    return q


def answer_format(answer: dict) -> str:
    parts = []
    if "label" in answer:
        parts.append('"label": "<category name exactly as written on the chart>"')
    if "value" in answer:
        parts.append('"value": <number>')
    return "{" + ", ".join(parts) + "}"


def build_instruction(question: dict, spec: dict) -> str:
    return (
        "# Visual task\n\n"
        "You are given a chart image (`image.png`). Answer the question using only what is "
        "visible in the image. Read values from the axes and gridlines where bars are not labelled.\n\n"
        f"**Question:** {question['text']}\n\n"
        "**Answer format:** reply with a single JSON object and nothing else, using exactly this shape:\n\n"
        f"```json\n{answer_format(question['answer'])}\n```\n"
    )


# ----------------------------------------------------------------------- rendering
def render(spec: dict, path: Path) -> dict:
    """Render the chart to PNG; return calibration metadata (geometry only, never the data)."""
    n = len(spec["categories"])
    vert = spec["orientation"] == "v"
    fig = plt.figure(figsize=(FIG_W, FIG_H), dpi=DPI)
    rect = [0.10, 0.21 if spec["rotate_labels"] else 0.14, 0.87, 0.67] if vert else [0.17, 0.12, 0.79, 0.76]
    ax = fig.add_axes(rect)
    ax.set_axisbelow(True)
    lo, hi = spec["axis_lo"], spec["axis_hi"]
    color = spec["bar_color"]
    if vert:
        ax.bar(range(n), spec["values"], width=0.62, color=color, zorder=3, linewidth=0)
        ax.set_xlim(-0.6, n - 0.4)
        ax.set_ylim(lo, hi)
        ax.set_xticks(range(n))
        ax.set_xticklabels(spec["categories"], rotation=35 if spec["rotate_labels"] else 0,
                           ha="right" if spec["rotate_labels"] else "center", fontsize=10)
        ax.set_yticks(range(lo, hi + 1, 10))
        ax.set_ylabel(spec["axis_title"], fontsize=10)
        value_axis = ax.yaxis
        grid_axis = "y"
    else:
        ax.barh(range(n), spec["values"], height=0.62, color=color, zorder=3, linewidth=0)
        ax.set_ylim(n - 0.4, -0.6)  # first category on top
        ax.set_xlim(lo, hi)
        ax.set_yticks(range(n))
        ax.set_yticklabels(spec["categories"], fontsize=10)
        ax.set_xticks(range(lo, hi + 1, 10))
        ax.set_xlabel(spec["axis_title"], fontsize=10)
        value_axis = ax.xaxis
        grid_axis = "x"
    ax.grid(axis=grid_axis, which="major", color="#c8c8c8", linewidth=0.8)
    if spec["minor_grid"]:
        value_axis.set_minor_locator(matplotlib.ticker.MultipleLocator(5))
        ax.grid(axis=grid_axis, which="minor", color="#e6e6e6", linewidth=0.5)
        ax.tick_params(which="minor", length=0)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.set_title(spec["title"], fontsize=13, loc="left", pad=12)
    value_texts = []
    if spec["show_labels"]:
        for i, v in enumerate(spec["values"]):
            if vert:
                value_texts.append(ax.text(i, v + 1.2, str(v), ha="center", va="bottom", fontsize=10,
                                           color="black", zorder=4))
            else:
                value_texts.append(ax.text(v + 1.2, i, str(v), ha="left", va="center", fontsize=10,
                                           color="black", zorder=4))
    fig.canvas.draw()
    bb = ax.get_window_extent()
    h_px = int(round(FIG_H * DPI))
    if vert:
        centers = [float(ax.transData.transform((i, 0))[0]) for i in range(n)]
    else:
        centers = [h_px - float(ax.transData.transform((0, i))[1]) for i in range(n)]
    def describe(t, kind, index):
        bb_t = t.get_window_extent()
        ax_d, ay_d = t.get_transform().transform(t.get_position())
        return dict(kind=kind, index=index, anchor_display=[float(ax_d), float(ay_d)],
                    ha=t.get_ha(), va=t.get_va(), rotation=float(t.get_rotation()),
                    rotation_mode=t.get_rotation_mode() or "default", fontsize=float(t.get_fontsize()),
                    bbox=[float(bb_t.x0), h_px - float(bb_t.y1), float(bb_t.x1), h_px - float(bb_t.y0)])

    tick_labels = ax.get_xticklabels() if vert else ax.get_yticklabels()
    texts = [describe(t, "category", i) for i, t in enumerate(tick_labels)]
    texts += [describe(t, "value", i) for i, t in enumerate(value_texts)]
    fig.savefig(path, dpi=DPI)
    plt.close(fig)
    return dict(texts=texts,
        width=int(round(FIG_W * DPI)), height=h_px, orientation=spec["orientation"],
        axes_left=float(bb.x0), axes_right=float(bb.x1),
        axes_top=h_px - float(bb.y1), axes_bottom=h_px - float(bb.y0),
        axis_lo=lo, axis_hi=hi, bar_color=color, centers=centers,
    )


# --------------------------------------------------------------------- task packages
def generate_tasks(n_tasks: int, seed: int, out_dir: Path) -> list[Path]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    diffs = ["easy", "medium", "hard"]
    dirs = []
    for i in range(n_tasks):
        diff = diffs[i % 3]
        spec = sample_spec(rng, diff)
        qtype = rng.choice(QTYPES_BY_DIFF[diff])
        q = make_question(rng, spec, qtype)
        tid = f"vtf-{seed}-{i:03d}"
        d = out_dir / tid
        (d / "reference").mkdir(parents=True, exist_ok=True)
        meta = render(spec, d / "image.png")
        (d / "instruction.md").write_text(build_instruction(q, spec), encoding="utf-8")
        data = dict(categories=spec["categories"], values=spec["values"], title=spec["title"],
                    axis_title=spec["axis_title"])
        (d / "reference" / "data.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
        (d / "reference" / "render_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
        ref = dict(type=q["type"], params=q["params"], answer=q["answer"], tolerance=q["tolerance"],
                   question=q["text"])
        (d / "reference" / "answer.json").write_text(json.dumps(ref, indent=2), encoding="utf-8")
        task = dict(id=tid, family="bar_chart", application=spec["domain"], difficulty=diff,
                    question_type=q["type"], orientation=spec["orientation"],
                    n_categories=len(spec["categories"]), labels_shown=spec["show_labels"],
                    truncated_axis=spec["truncated"], rotated_labels=spec["rotate_labels"],
                    seed=seed, index=i)
        (d / "task.json").write_text(json.dumps(task, indent=2), encoding="utf-8")
        dirs.append(d)
    return dirs
