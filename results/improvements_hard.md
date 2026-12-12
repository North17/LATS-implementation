# Improvements vs baseline: HumanEval, 30 problems (baseline tag 'hard')

Base LM (single attempt, no tests): 53.3%

## Reflexion

| Configuration | pass@1 | Change | Fixed | Broken | Tokens / problem | Token change |
|---|---|---|---|---|---|---|
| Baseline (paper) | 16/30 (53.3%) | | | | 6,912 | |
| 1. Error-specific reflection | 17/30 (56.7%) | +3.3 | 1 | 0 | 7,631 | +10% |
| 2. Test filtering | 18/30 (60.0%) | +6.7 | 2 | 0 | 5,470 | -21% |
| 3. Weighted tests | 18/30 (60.0%) | +6.7 | 2 | 0 | 6,973 | +1% |
| All three | 16/30 (53.3%) | +0.0 | 1 | 1 | 6,588 | -5% |

- 1. Error-specific reflection: fixed HumanEval/115; broken none
- 2. Test filtering: fixed HumanEval/109, HumanEval/115; broken none
- 3. Weighted tests: fixed HumanEval/100, HumanEval/115; broken none
- All three: fixed HumanEval/115; broken HumanEval/128

## LATS

| Configuration | pass@1 | Change | Fixed | Broken | Tokens / problem | Token change |
|---|---|---|---|---|---|---|
| Baseline (paper) | 18/30 (60.0%) | | | | 13,801 | |
| 1. Error-specific reflection | 18/30 (60.0%) | +0.0 | 1 | 1 | 16,004 | +16% |
| 2. Test filtering | 19/30 (63.3%) | +3.3 | 2 | 1 | 9,062 | -34% |
| 3. Weighted tests | 18/30 (60.0%) | +0.0 | 1 | 1 | 14,361 | +4% |
| All three | 17/30 (56.7%) | -3.3 | 1 | 2 | 9,987 | -28% |

- 1. Error-specific reflection: fixed HumanEval/101; broken HumanEval/126
- 2. Test filtering: fixed HumanEval/109, HumanEval/129; broken HumanEval/126
- 3. Weighted tests: fixed HumanEval/127; broken HumanEval/126
- All three: fixed HumanEval/127; broken HumanEval/126, HumanEval/128

## Why programs failed (failures seen at reflection time)

| Run | logical | runtime | syntax | timeout | edge case |
|---|---|---|---|---|---|
| 1. Error-specific reflection, Reflexion | 210 (91%) | 4 (2%) | 0 (0%) | 16 (7%) | 37 (16%) |
| 1. Error-specific reflection, LATS | 204 (90%) | 22 (10%) | 0 (0%) | 0 (0%) | 34 (15%) |
| 3. Weighted tests, Reflexion | 243 (98%) | 4 (2%) | 0 (0%) | 0 (0%) | 38 (15%) |
| 3. Weighted tests, LATS | 179 (82%) | 20 (9%) | 0 (0%) | 18 (8%) | 30 (14%) |
| All three, Reflexion | 119 (86%) | 4 (3%) | 0 (0%) | 16 (12%) | 14 (10%) |
| All three, LATS | 98 (88%) | 12 (11%) | 0 (0%) | 1 (1%) | 14 (13%) |

Edge case is a tag on top of the other categories (its % is of all failures).

Fixed / Broken: problems solved only with / only without the change. With 30 problems, one problem = 3.3 points: treat small differences as noise.
