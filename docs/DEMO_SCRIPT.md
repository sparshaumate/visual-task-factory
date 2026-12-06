# Walkthrough video script (~4–5 min, screen-record the terminal + a few images)

1. **(20 s) Problem.** "Visual Task Factory: synthetic chart-reading tasks with independently verified answers. Application: business dashboards; wrong reads cause wrong decisions."
2. **(40 s) Generate.** `python -m vtf generate --n 60 --seed 7 --out tasks`. Open `tasks/vtf-7-002/` — show `image.png` (truncated axis, no bar labels), `instruction.md`, then `reference/answer.json`.
3. **(60 s) Validate.** `python -m vtf validate --tasks tasks`. Explain C3 (second implementation), C4/C5 (values measured from pixels), C7 (label text re-rendered).
4. **(60 s) Mutation test.** `python -m vtf mutate --tasks tasks`. Say: "the first validator version let 46 category-swap mutants survive; we added C7 and now 247/247 are killed."
5. **(30 s) Harness sanity.** `evaluate --provider oracle` → 100 %, `--provider nop` → 0 %.
6. **(60 s) Real model.** `evaluate --provider anthropic --model ...`. Open `results/.../REPORT.md`; show weakest slice and one failure from `failures.json` next to its image.
7. **(20 s) Repeatability.** `docker build` / `run_demo.sh`; mention seeded generation and limitations.
