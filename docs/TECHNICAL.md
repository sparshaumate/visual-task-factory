# Technical explanation

## Design decisions
* **Synthetic-by-construction ground truth.** Charts are rendered from data we choose, so the
  answer is known exactly; no human labelling, no ambiguity about "what the chart says".
* **Lattice design.** All values are distinct multiples of 5 within one chart. Distinctness removes
  ties from every ranking question; the 5-unit lattice makes "sufficient evidence" testable: a bar
  5 units taller is ≈ 17 px taller at 900×560, far above the 0.14-unit measured error.
* **Independence of validation.** Validation never calls the generator's answer code. It (1)
  re-derives answers with a separate implementation and (2) measures the picture itself.
* **Difficulty is parameterised** (categories, labels on/off, minor gridlines, truncated axis,
  orientation, rotated labels) so weaknesses can be attributed to a specific visual factor.
* **Harness sanity.** `oracle` (100 %) and `nop` (0 %) providers, mirroring Harbor's oracle/nop,
  prove scoring is correct and nothing is free.
* **Repeatability.** Seeded generation, pinned CLI, Dockerfile, deterministic rendering (Agg).

## Core assumptions
* The model receives only `image.png` + `instruction.md` and answers in JSON.
* Numeric scoring tolerance is 0 for labelled bars and 2 units otherwise (< half the lattice step).
* Label comparison is case-insensitive exact match on the category string.

## Reused components
matplotlib (rendering), numpy/Pillow (pixel analysis), Anthropic SDK (model calls), pytest.

## Models
Evaluated model is selected with `--model`; default `claude-sonnet-5-5`. Any Anthropic model id works.

## Task variation strategy
5 domains × 3 difficulty tiers × 7 question types × orientation × truncation × label visibility ×
4–12 categories. Variation is in the visual structure and reasoning required, not wording.

## Known limits / manual fixes
See README §5 (validator blind spot found by mutation testing and fixed with check C7) and §7.
