"""Evaluate a multimodal model on the generated tasks and report strengths/weaknesses.

Providers
  anthropic : real model via the Anthropic API (key in ANTHROPIC_API_KEY)
  openai    : real model via the OpenAI API (key in OPENAI_API_KEY; pass --model explicitly)
  openai    : real model via the OpenAI API (key in OPENAI_API_KEY); no extra package needed
  oracle    : returns the reference answer  -> must score 100%  (checks the scoring harness)
  nop       : returns nothing               -> must score 0%    (checks nothing is free)
  file      : replays answers from a JSON file {task_id: raw_reply} - for evaluations run by
              hand in a chat interface (no API key); only the listed tasks are scored
The model only ever sees `instruction.md` and `image.png` - never `reference/`.
"""
from __future__ import annotations

import base64
import json
import re
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

DEFAULT_MODEL = "claude-sonnet-5-5"


# ----------------------------------------------------------------------- parsing/scoring
def parse_answer(text: str) -> dict | None:
    """Extract the first JSON object from a model reply."""
    if not text:
        return None
    m = re.search(r"\{.*?\}", text, flags=re.S)
    if not m:
        return None
    try:
        obj = json.loads(m.group(0))
    except json.JSONDecodeError:
        return None
    return obj if isinstance(obj, dict) else None


def _num(x):
    if isinstance(x, (int, float)):
        return float(x)
    return float(re.sub(r"[^\d.\-]", "", str(x)))


def score(pred: dict | None, ref: dict) -> dict:
    """Return {correct, label_ok, value_ok, abs_error}."""
    truth, tol = ref["answer"], ref.get("tolerance", 0.0)
    out = {"correct": False, "label_ok": None, "value_ok": None, "abs_error": None}
    if not pred:
        return out
    ok = True
    if "label" in truth:
        got = str(pred.get("label", "")).strip().casefold()
        out["label_ok"] = got == str(truth["label"]).strip().casefold()
        ok &= out["label_ok"]
    if "value" in truth:
        try:
            err = abs(_num(pred.get("value")) - float(truth["value"]))
            out["abs_error"] = err
            out["value_ok"] = err <= tol
        except (TypeError, ValueError):
            out["value_ok"] = False
        ok &= bool(out["value_ok"])
    out["correct"] = bool(ok)
    return out


# --------------------------------------------------------------------------- providers
def _anthropic_call(model: str, instruction: str, image_path: Path, retries: int = 4) -> str:
    import anthropic  # lazy import so oracle/nop work without the SDK

    client = anthropic.Anthropic()
    b64 = base64.standard_b64encode(image_path.read_bytes()).decode()
    content = [
        {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": b64}},
        {"type": "text", "text": instruction},
    ]
    for attempt in range(retries):
        try:
            msg = client.messages.create(model=model, max_tokens=400,
                                         messages=[{"role": "user", "content": content}])
            return "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")
        except Exception as e:  # noqa: BLE001
            if attempt == retries - 1:
                return f"__ERROR__ {e}"
            time.sleep(2 ** attempt)
    return ""


def _openai_call(model: str, instruction: str, image_path: Path, retries: int = 4) -> str:
    """OpenAI Chat Completions with an image. Uses only the standard library."""
    import os
    import urllib.error
    import urllib.request

    base = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    key = os.environ.get("OPENAI_API_KEY", "")
    b64 = base64.standard_b64encode(image_path.read_bytes()).decode()
    body = json.dumps({
        "model": model,
        "max_completion_tokens": 2000,  # headroom in case the model spends tokens on reasoning
        "messages": [{"role": "user", "content": [
            {"type": "text", "text": instruction},
            {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}},
        ]}],
    }).encode()
    for attempt in range(retries):
        try:
            req = urllib.request.Request(
                f"{base}/chat/completions", data=body,
                headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
            with urllib.request.urlopen(req, timeout=120) as r:
                data = json.loads(r.read())
            return data["choices"][0]["message"]["content"] or ""
        except urllib.error.HTTPError as e:
            detail = e.read().decode(errors="replace")[:300]
            # auth / bad model / no credit will not fix themselves on retry
            if e.code in (400, 401, 403, 404, 429 if "insufficient_quota" in detail else -1) or attempt == retries - 1:
                return f"__ERROR__ HTTP {e.code}: {detail}"
            time.sleep(2 ** attempt)
        except Exception as e:  # noqa: BLE001
            if attempt == retries - 1:
                return f"__ERROR__ {e}"
            time.sleep(2 ** attempt)
    return ""


def _openai_call(model: str, instruction: str, image_path: Path, retries: int = 4) -> str:
    from openai import OpenAI  # lazy import

    client = OpenAI()
    b64 = base64.standard_b64encode(image_path.read_bytes()).decode()
    content = [
        {"type": "text", "text": instruction},
        {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}},
    ]
    for attempt in range(retries):
        try:
            r = client.chat.completions.create(model=model, max_completion_tokens=2000,
                                               messages=[{"role": "user", "content": content}])
            return r.choices[0].message.content or ""
        except Exception as e:  # noqa: BLE001
            if attempt == retries - 1:
                return f"__ERROR__ {e}"
            time.sleep(2 ** attempt)
    return ""


def run_provider(provider: str, model: str, task_dir: Path, answers: dict | None = None) -> str:
    if provider == "oracle":
        ref = json.loads((task_dir / "reference" / "answer.json").read_text())
        return json.dumps(ref["answer"])
    if provider == "nop":
        return ""
    if provider == "file":
        return (answers or {}).get(task_dir.name, "")
    if provider == "anthropic":
        return _anthropic_call(model, (task_dir / "instruction.md").read_text(), task_dir / "image.png")
    if provider == "openai":
        return _openai_call(model, (task_dir / "instruction.md").read_text(), task_dir / "image.png")
    if provider == "openai":
        return _openai_call(model, (task_dir / "instruction.md").read_text(), task_dir / "image.png")
    raise ValueError(provider)


# ------------------------------------------------------------------------------ report
def _slice(rows, key):
    agg = defaultdict(lambda: [0, 0])
    for r in rows:
        k = str(r["task"][key])
        agg[k][0] += int(r["score"]["correct"])
        agg[k][1] += 1
    return {k: dict(correct=a, total=b, accuracy=round(a / b, 3)) for k, (a, b) in sorted(agg.items())}


def evaluate(tasks_dir: Path, out_dir: Path, provider: str, model: str = DEFAULT_MODEL,
             workers: int = 4, limit: int | None = None, answers_file: Path | None = None) -> dict:
    tasks_dir, out_dir = Path(tasks_dir), Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    dirs = sorted(p for p in tasks_dir.iterdir() if (p / "task.json").exists())
    answers = None
    if provider == "file":
        answers = json.loads(Path(answers_file).read_text(encoding="utf-8"))
        dirs = [d for d in dirs if d.name in answers]  # score only the tasks that were answered
    if limit:
        dirs = dirs[:limit]

    def one(d: Path):
        raw = run_provider(provider, model, d, answers)
        ref = json.loads((d / "reference" / "answer.json").read_text())
        pred = parse_answer(raw)
        return dict(task=json.loads((d / "task.json").read_text()), question=ref["question"],
                    truth=ref["answer"], raw=raw, pred=pred, score=score(pred, ref))

    w = 1 if provider in ("oracle", "nop") else workers
    with ThreadPoolExecutor(max_workers=w) as ex:
        rows = list(ex.map(one, dirs))

    (out_dir / "responses.jsonl").write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
    total = len(rows)
    correct = sum(r["score"]["correct"] for r in rows)
    summary = dict(provider=provider, model=model if provider in ("anthropic", "openai", "file") else None,
                   tasks=total, correct=correct, accuracy=round(correct / total, 4) if total else None,
                   by_difficulty=_slice(rows, "difficulty"), by_question_type=_slice(rows, "question_type"),
                   by_orientation=_slice(rows, "orientation"), by_labels_shown=_slice(rows, "labels_shown"),
                   by_truncated_axis=_slice(rows, "truncated_axis"), by_n_categories=_slice(rows, "n_categories"),
                   api_errors=sum(1 for r in rows if str(r["raw"]).startswith("__ERROR__")),
                   first_api_error=next((r["raw"][:400] for r in rows if str(r["raw"]).startswith("__ERROR__")), None))
    failures = [dict(id=r["task"]["id"], difficulty=r["task"]["difficulty"], question=r["question"],
                     truth=r["truth"], predicted=r["pred"], raw=r["raw"][:300],
                     features={k: r["task"][k] for k in ("question_type", "orientation", "n_categories",
                                                         "labels_shown", "truncated_axis")})
                for r in rows if not r["score"]["correct"]]
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    (out_dir / "failures.json").write_text(json.dumps(failures, indent=2), encoding="utf-8")
    (out_dir / "REPORT.md").write_text(render_report(summary, failures), encoding="utf-8")
    return summary


def _table(title: str, d: dict) -> str:
    lines = [f"### {title}", "", "| slice | correct / total | accuracy |", "|---|---|---|"]
    for k, v in d.items():
        lines.append(f"| {k} | {v['correct']} / {v['total']} | {v['accuracy']:.1%} |")
    return "\n".join(lines) + "\n"


def render_report(s: dict, failures: list) -> str:
    head = (f"# Evaluation report - provider `{s['provider']}`"
            + (f", model `{s['model']}`" if s["model"] else "") + "\n\n"
            f"Overall: **{s['correct']} / {s['tasks']} = {s['accuracy']:.1%}** "
            f"(API errors: {s['api_errors']})\n\n")
    body = "\n".join([
        _table("By difficulty", s["by_difficulty"]),
        _table("By question type", s["by_question_type"]),
        _table("By orientation (v = vertical, h = horizontal)", s["by_orientation"]),
        _table("Value labels printed on bars?", s["by_labels_shown"]),
        _table("Truncated (non-zero) value axis?", s["by_truncated_axis"]),
        _table("By number of categories", s["by_n_categories"]),
    ])
    fails = ["", f"## Failure cases ({len(failures)})", ""]
    for f in failures[:15]:
        fails.append(f"- `{f['id']}` ({f['difficulty']}, {f['features']['question_type']}): "
                     f"{f['question']} -> truth `{json.dumps(f['truth'])}`, predicted `{json.dumps(f['predicted'])}`")
    if len(failures) > 15:
        fails.append(f"- ... and {len(failures) - 15} more in failures.json")
    return head + body + "\n".join(fails) + "\n"
