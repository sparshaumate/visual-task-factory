# Evaluation report - provider `nop`

Overall: **0 / 60 = 0.0%** (API errors: 0)

### By difficulty

| slice | correct / total | accuracy |
|---|---|---|
| easy | 0 / 20 | 0.0% |
| hard | 0 / 20 | 0.0% |
| medium | 0 / 20 | 0.0% |

### By question type

| slice | correct / total | accuracy |
|---|---|---|
| count_above | 0 / 11 | 0.0% |
| diff_two | 0 / 6 | 0.0% |
| max_label | 0 / 12 | 0.0% |
| max_margin | 0 / 7 | 0.0% |
| min_label | 0 / 15 | 0.0% |
| rank_k | 0 / 4 | 0.0% |
| sum_two | 0 / 5 | 0.0% |

### By orientation (v = vertical, h = horizontal)

| slice | correct / total | accuracy |
|---|---|---|
| h | 0 / 19 | 0.0% |
| v | 0 / 41 | 0.0% |

### Value labels printed on bars?

| slice | correct / total | accuracy |
|---|---|---|
| False | 0 / 40 | 0.0% |
| True | 0 / 20 | 0.0% |

### Truncated (non-zero) value axis?

| slice | correct / total | accuracy |
|---|---|---|
| False | 0 / 44 | 0.0% |
| True | 0 / 16 | 0.0% |

### By number of categories

| slice | correct / total | accuracy |
|---|---|---|
| 10 | 0 / 6 | 0.0% |
| 11 | 0 / 8 | 0.0% |
| 12 | 0 / 4 | 0.0% |
| 4 | 0 / 6 | 0.0% |
| 5 | 0 / 14 | 0.0% |
| 6 | 0 / 8 | 0.0% |
| 7 | 0 / 6 | 0.0% |
| 8 | 0 / 6 | 0.0% |
| 9 | 0 / 2 | 0.0% |

## Failure cases (60)

- `vtf-7-000` (easy, max_label): Which category has the highest value? -> truth `{"label": "Dunmore"}`, predicted `null`
- `vtf-7-001` (medium, count_above): How many categories have a value above 50? -> truth `{"value": 3}`, predicted `null`
- `vtf-7-002` (hard, max_margin): Which category has the highest value, and by how much does it exceed the second-highest category? -> truth `{"label": "Line 9", "value": 5}`, predicted `null`
- `vtf-7-003` (easy, min_label): Which category has the lowest value? -> truth `{"label": "Line 5"}`, predicted `null`
- `vtf-7-004` (medium, diff_two): How much higher is the value for Plant D than the value for Plant A? -> truth `{"value": 70}`, predicted `null`
- `vtf-7-005` (hard, rank_k): Which category has the third-highest value? -> truth `{"label": "South"}`, predicted `null`
- `vtf-7-006` (easy, min_label): Which category has the lowest value? -> truth `{"label": "Plant A"}`, predicted `null`
- `vtf-7-007` (medium, max_label): Which category has the highest value? -> truth `{"label": "Line 3"}`, predicted `null`
- `vtf-7-008` (hard, sum_two): What is the combined value of Plant G and Plant C? -> truth `{"value": 95}`, predicted `null`
- `vtf-7-009` (easy, min_label): Which category has the lowest value? -> truth `{"label": "Lakeview"}`, predicted `null`
- `vtf-7-010` (medium, count_above): How many categories have a value above 80? -> truth `{"value": 2}`, predicted `null`
- `vtf-7-011` (hard, count_above): How many categories have a value above 30? -> truth `{"value": 10}`, predicted `null`
- `vtf-7-012` (easy, diff_two): How much higher is the value for Southwest than the value for Mountain? -> truth `{"value": 25}`, predicted `null`
- `vtf-7-013` (medium, min_label): Which category has the lowest value? -> truth `{"label": "Southwest"}`, predicted `null`
- `vtf-7-014` (hard, count_above): How many categories have a value above 60? -> truth `{"value": 7}`, predicted `null`
- ... and 45 more in failures.json
