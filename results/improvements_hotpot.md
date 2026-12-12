# Improvements vs baseline: HotPotQA, 30 problems (baseline tag 'hotpot')

ReAct (one trajectory): 23.3%

## Reflexion

| Configuration | EM | Change | Fixed | Broken | Tokens / problem | Token change |
|---|---|---|---|---|---|---|
| Baseline (paper + answer checks) | 11/30 (36.7%) | | | | 10,450 | |
| 1. Error-specific reflection | 12/30 (40.0%) | +3.3 | 2 | 1 | 10,255 | -2% |

- 1. Error-specific reflection: fixed HotPotQA/10, HotPotQA/19; broken HotPotQA/2

## LATS

| Configuration | EM | Change | Fixed | Broken | Tokens / problem | Token change |
|---|---|---|---|---|---|---|
| Baseline (paper + answer checks) | 11/30 (36.7%) | | | | 27,692 | |
| 1. Error-specific reflection | 8/30 (26.7%) | -10.0 | 1 | 4 | 30,664 | +11% |
| 2. Check filtering | 9/30 (30.0%) | -6.7 | 0 | 2 | 28,956 | +5% |
| 3. Weighted checks | 9/30 (30.0%) | -6.7 | 0 | 2 | 27,886 | +1% |
| All three | 13/30 (43.3%) | +6.7 | 2 | 0 | 27,921 | +1% |
| Paper, no answer checks | 10/30 (33.3%) | -3.3 | 0 | 1 | 29,054 | +5% |

- 1. Error-specific reflection: fixed HotPotQA/21; broken HotPotQA/1, HotPotQA/16, HotPotQA/19, HotPotQA/26
- 2. Check filtering: fixed none; broken HotPotQA/1, HotPotQA/19
- 3. Weighted checks: fixed none; broken HotPotQA/1, HotPotQA/26
- All three: fixed HotPotQA/10, HotPotQA/15; broken none
- Paper, no answer checks: fixed none; broken HotPotQA/26

## Why trajectories failed (failures seen at reflection time)

| Run | invalid_action | search_miss | lookup_miss | loop | ungrounded_answer | answer_format | wrong_answer | step_limit |
|---|---|---|---|---|---|---|---|---|
| Baseline (paper + answer checks), Reflexion | 1 (1%) | 30 (37%) | 0 (0%) | 3 (4%) | 22 (27%) | 0 (0%) | 22 (27%) | 3 (4%) |
| Baseline (paper + answer checks), LATS | 0 (0%) | 18 (22%) | 0 (0%) | 4 (5%) | 16 (20%) | 0 (0%) | 43 (53%) | 0 (0%) |
| 1. Error-specific reflection, Reflexion | 0 (0%) | 30 (38%) | 0 (0%) | 2 (3%) | 19 (24%) | 0 (0%) | 27 (34%) | 1 (1%) |
| 1. Error-specific reflection, LATS | 0 (0%) | 29 (35%) | 1 (1%) | 0 (0%) | 20 (24%) | 1 (1%) | 30 (37%) | 1 (1%) |
| 2. Check filtering, LATS | 0 (0%) | 22 (29%) | 1 (1%) | 1 (1%) | 21 (28%) | 1 (1%) | 30 (39%) | 0 (0%) |
| 3. Weighted checks, LATS | 0 (0%) | 22 (28%) | 0 (0%) | 0 (0%) | 16 (21%) | 1 (1%) | 37 (47%) | 2 (3%) |
| All three, LATS | 0 (0%) | 20 (29%) | 0 (0%) | 1 (1%) | 20 (29%) | 1 (1%) | 28 (40%) | 0 (0%) |
| Paper, no answer checks, LATS | 0 (0%) | 26 (33%) | 2 (3%) | 3 (4%) | 14 (18%) | 2 (3%) | 31 (39%) | 1 (1%) |

Fixed / Broken: problems solved only with / only without the change. With 30 problems, one problem = 3.3 points: treat small differences as noise.
