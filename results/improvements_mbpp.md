# Improvements vs baseline: MBPP, 30 problems (baseline tag 'mbpp')

Base LM (single attempt, no tests): 53.3%

## Reflexion

| Configuration | pass@1 | Change | Fixed | Broken | Tokens / problem | Token change |
|---|---|---|---|---|---|---|
| Baseline (paper) | 15/30 (50.0%) | | | | 6,557 | |
| 1. Error-specific reflection | 15/30 (50.0%) | +0.0 | 0 | 0 | 7,768 | +18% |
| 2. Test filtering | 14/30 (46.7%) | -3.3 | 0 | 1 | 5,868 | -11% |
| 3. Weighted tests | 16/30 (53.3%) | +3.3 | 1 | 0 | 6,165 | -6% |
| All three | 15/30 (50.0%) | +0.0 | 0 | 0 | 7,040 | +7% |

- 2. Test filtering: fixed none; broken MBPP/446
- 3. Weighted tests: fixed MBPP/429; broken none

## LATS

| Configuration | pass@1 | Change | Fixed | Broken | Tokens / problem | Token change |
|---|---|---|---|---|---|---|
| Baseline (paper) | 16/30 (53.3%) | | | | 12,023 | |
| 1. Error-specific reflection | 17/30 (56.7%) | +3.3 | 2 | 1 | 14,485 | +20% |
| 2. Test filtering | 15/30 (50.0%) | -3.3 | 2 | 3 | 11,573 | -4% |
| 3. Weighted tests | 15/30 (50.0%) | -3.3 | 2 | 3 | 12,715 | +6% |
| All three | 17/30 (56.7%) | +3.3 | 3 | 2 | 12,798 | +6% |

- 1. Error-specific reflection: fixed MBPP/249, MBPP/446; broken MBPP/473
- 2. Test filtering: fixed MBPP/446, MBPP/92; broken MBPP/415, MBPP/429, MBPP/473
- 3. Weighted tests: fixed MBPP/249, MBPP/265; broken MBPP/415, MBPP/429, MBPP/473
- All three: fixed MBPP/249, MBPP/265, MBPP/446; broken MBPP/415, MBPP/473

## Why programs failed (failures seen at reflection time)

| Run | logical | runtime | syntax | timeout | edge case |
|---|---|---|---|---|---|
| 1. Error-specific reflection, Reflexion | 284 (70%) | 71 (17%) | 51 (13%) | 0 (0%) | 67 (17%) |
| 1. Error-specific reflection, LATS | 254 (77%) | 69 (21%) | 6 (2%) | 0 (0%) | 65 (20%) |
| 2. Test filtering, Reflexion | 263 (76%) | 61 (18%) | 24 (7%) | 0 (0%) | 66 (19%) |
| 2. Test filtering, LATS | 208 (78%) | 51 (19%) | 6 (2%) | 0 (0%) | 58 (22%) |
| 3. Weighted tests, Reflexion | 269 (73%) | 78 (21%) | 24 (6%) | 0 (0%) | 74 (20%) |
| 3. Weighted tests, LATS | 227 (75%) | 69 (23%) | 6 (2%) | 0 (0%) | 73 (24%) |
| All three, Reflexion | 264 (75%) | 62 (18%) | 24 (7%) | 0 (0%) | 70 (20%) |
| All three, LATS | 221 (75%) | 66 (23%) | 6 (2%) | 0 (0%) | 58 (20%) |

Edge case is a tag on top of the other categories (its % is of all failures).

Fixed / Broken: problems solved only with / only without the change. With 30 problems, one problem = 3.3 points: treat small differences as noise.
