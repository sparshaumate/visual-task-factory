# Visual Task Factory — Innodata AI Hackathon, Track 2

An automated pipeline that **generates synthetic chart images, questions about them, and
reference answers that are verified independently of the model under test**, then uses the
tasks to measure where frontier multimodal models are strong or weak.

> \*\*Team:\*\* Aivoryx  ·  \*\*Track:\*\* 2 – Visual Problem \& Model Evaluation

## 1\. The visual problem

**Image family:** synthetic bar charts (vertical / horizontal, labelled / unlabelled bars,
zero-based or truncated value axis, 4–12 categories, rotated labels).

**Application:** reading operational dashboards — regional sales, support-ticket backlog,
ER wait times, plant energy use, production defects.

**Why errors matter.** A model that mis-reads which region is lowest, or by how much a
team exceeds another, produces wrong staffing, inventory or safety decisions *with
confidence*. Two of the failure modes are real-world traps that the generator turns into
test knobs: (a) **truncated axes**, which make bar heights non-proportional to values, and
(b) **unlabelled bars**, where the number must be read off gridlines rather than OCR'd.

**How the synthetic examples represent the challenge.** Difficulty is controlled, not
random: easy = 4–5 labelled bars; medium = 6–8 unlabelled bars, optional truncation;
hard = 9–12 unlabelled bars, major gridlines only, truncation likely, rotated labels.
Questions need *reading + comparing + arithmetic*: highest/lowest, k-th highest,
difference, sum, margin over runner-up, count above a threshold.

## 2\. Pipeline

```
 sample spec ──► render PNG (matplotlib) ──► question + reference answer (from the data)
 (domain, n, orientation, truncation, labels)          │
                                                       ▼
              task package: image.png · instruction.md · task.json · reference/{answer,data,render\_meta}.json
                                                       │
        independent validation (C1–C7)  ◄─────────────┤──────────►  model evaluation
        + mutation testing of the validator                         (sees ONLY image + instruction)
```

Task package (mirrors the Track-1 idea that only the instruction is visible to the model):

|file|visible to model|purpose|
|-|-|-|
|`image.png`|yes|the chart|
|`instruction.md`|yes|question + required JSON answer format|
|`task.json`|no|difficulty, orientation, question type, … (used for slicing results)|
|`reference/answer.json`|no|ground-truth answer, question params, tolerance|
|`reference/data.json`|no|the plotted data|
|`reference/render\_meta.json`|no|geometry for the validator (axes box, axis range, bar colour, text anchors)|

## 3\. How reference answers are validated *independently of the model*

The answer is true by construction, but we do not rely on that. `vtf/validate.py` checks:

|check|what it proves|
|-|-|
|C1 schema|package complete and consistent|
|C2 no-leak|instruction text does not reveal any plotted value|
|C3 recompute|answer re-derived from the data with a **second, ranking-based implementation**|
|C4 pixels|every bar's value **measured from image pixels alone** (colour segmentation + axis calibration) equals the data once snapped to the 5-unit lattice|
|C5 end-to-end|the answer derived **from the pixel-measured values** equals the reference → the image alone is sufficient evidence|
|C6 margins|values distinct, threshold ≥ 5 units from every bar → no ambiguous answers|
|C7 text|each category name / printed value, **re-rendered in isolation, matches the ink in the image** at its position → every bar really carries the label the answer logic uses|

**Mutation testing** (`vtf/mutation.py`): five deliberate corruptions (wrong label, answer +5,
corrupted data, swapped category names, another task's image) must all be rejected.

## 4\. Quick start

```bash
pip install -r requirements.txt
bash run\_demo.sh                       # generate → validate → mutate → oracle/nop baselines
export ANTHROPIC\_API\_KEY=...           # then run again to also evaluate a real model
VTF\_MODEL=claude-sonnet-5-5 bash run\_demo.sh
```

Docker (judges): `docker build -t vtf . \&\& docker run --rm -e ANTHROPIC\_API\_KEY vtf`

Individual commands:

```bash
python -m vtf generate --n 60 --seed 7 --out tasks
python -m vtf validate --tasks tasks
python -m vtf mutate   --tasks tasks
python -m vtf evaluate --tasks tasks --provider anthropic --model claude-sonnet-5-5
python -m vtf evaluate --tasks tasks --provider openai --model <vision-capable-model>   # OPENAI\_API\_KEY
python -m vtf evaluate --tasks tasks --provider file --answers results/manual\_claude\_run/answers.json   # replay hand-run answers
python -m vtf evaluate --tasks tasks --provider oracle     # must be 100 %
python -m vtf evaluate --tasks tasks --provider nop        # must be 0 %
pytest -q tests
```

Generation is fully seeded: the same `--seed` reproduces identical tasks.

## 5\. Validation evidence (included in `results/`)

|evidence|result|
|-|-|
|60 sample tasks (seed 7), checks C1–C7|**60 / 60 pass** (`results/validation\_report.json`)|
|180 extra tasks (seeds 1–3)|**180 / 180 pass**|
|pixel measurement error vs. data|**max 0.14 axis units** (bars are 5 units apart)|
|mutation test, 60 tasks|**247 / 247 mutants killed** (`results/mutation\_report.json`)|
|mutation test, extra seed|126 / 126 killed|
|harness sanity|oracle **100 %**, nop **0 %** (`results/eval\_oracle`, `results/eval\_nop`)|
|unit tests|`pytest` – 6 passed|

**Documented fix found by mutation testing.** The first validator version (C1–C6) killed only
201 / 247 mutants: swapping two category names survived 46 / 60 times, because pixels were
checked positionally and never tied to the *labels*. We added check C7 (text re-rendering);
the category-swap mutant is now killed 60 / 60. This is why the mutation suite exists.

## 6\. Model findings

**Run:** Claude Sonnet 5.5 (`claude-sonnet-5-5`), run by hand in the Claude chat interface (no API key
available in time). 30 tasks (`vtf-7-000 … vtf-7-030`, excluding `vtf-7-002`, whose image had been
viewed earlier), 10 per difficulty tier. Each chart image and its `instruction.md` question were read,
the answer was written to `results/manual\_claude\_run/answers.json` **before** any scoring and without
opening `reference/`, then scored with the pipeline's own scorer:
`python -m vtf evaluate --tasks tasks --provider file --answers results/manual\_claude\_run/answers.json`.
Full report: `results/manual\_claude\_run/eval/REPORT.md`.

|slice|result|
|-|-|
|overall|**30 / 30 (100 %)**|
|easy / medium / hard|11/11 · 10/10 · 9/9|
|unlabelled bars (values read from gridlines)|19 / 19|
|truncated (non-zero) value axis|6 / 6|
|horizontal bars|7 / 7|
|10–12 categories|8 / 8|
|every question type (count, diff, sum, margin, rank, min, max)|100 % each|

**What this tells us**

* **Strength:** for clean synthetic bar charts, a frontier multimodal model reads categories, values
on gridlines, truncated axes and multi-step arithmetic reliably — the pipeline's validity checks
(answers recoverable from pixels) match what a strong model actually sees.
* **Ceiling effect = main finding about the benchmark:** with all-multiples-of-5 data, distinct values
and clean rendering, **the current difficulty tiers do not separate a frontier model from perfect**,
so no weakness could be located in 30 tasks. This is a limit of the benchmark, not evidence that
the model is flawless on real dashboards.
* **Next step (harder tiers the generator already has hooks for):** values that differ by 1–2 units,
dense 25–40 bar charts, no gridlines, dual axes / stacked bars, noisy styling and low resolution.

**Caveats (please read):** n = 30 only; one model; run manually by the same assistant that built the
pipeline (answers were committed before scoring, but this is not an independent third-party run).
Use `--provider openai|anthropic` to reproduce at scale with an API key.

## 7\. Limitations (honest)

* One image family (bar charts); values are integer multiples of 5 → tolerance-based numeric
scoring is effectively exact.
* The pixel check uses axis range / geometry from the renderer as calibration; it does not
OCR the tick labels (C7 covers category and value text, not axis tick numbers).
* Tasks are single-chart; no multi-chart reasoning or real-world scanned dashboards.

## 8\. AI tools declared

Claude (Anthropic) was used to help write this code and documentation. The evaluated model is
whichever is passed via `--model`.

