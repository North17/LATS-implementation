# Test filtering: analysis (30 problems, runs 'mbpp' vs 'mbpp_filtered')

## Results

| Method | Tests as written | Filtered tests | Fixed | Broken | Tokens/problem (written → filtered) |
|---|---|---|---|---|---|
| Base LM | 16/30 (53.3%) | 16/30 (53.3%) | 0 | 0 | 261 → 260 |
| Reflexion | 15/30 (50.0%) | 14/30 (46.7%) | 0 | 1 | 6,557 → 5,868 |
| LATS | 16/30 (53.3%) | 15/30 (50.0%) | 2 | 3 | 12,023 → 11,573 |

Fixed / Broken: problems solved only with filtering / only without it.
Filtered token figures include the filter's own cost (not charged to Base LM, which never uses the internal tests).

- Reflexion: fixed none; broken MBPP/446
- LATS: fixed MBPP/446, MBPP/92; broken MBPP/415, MBPP/429, MBPP/473

## Test quality (checked against the reference solution)

- Internal tests before filtering: 188, of which 74 wrong (39%).
- Dropped by the filter: 11, of which 11 wrong (100%) and 0 correct.
- Wrong tests left after filtering: 63 (was 74).
- Correct first attempts (Base LM) that failed at least one internal test: 10 of 16 before filtering, 6 after.

## Dropped tests

| Problem | Test | Really wrong? |
|---|---|---|
| MBPP/106 | `assert add_lists([1, 2, 3], (1, 2)) == (1, 2, 3, 1, 2)` | yes |
| MBPP/106 | `assert add_lists([1, 2, 3], (1)) == (1, 2, 3, 1)` | yes |
| MBPP/12 | `assert sort_matrix([[5, 3, 2], [4, 1, 6], [7, 8, 9]]) == [[4, 1, 6], [5, 3, 2], [7, 8, 9]]` | yes |
| MBPP/12 | `assert sort_matrix([[10, 20, 30], [40, 50, 60], [70, 80, 90]]) == [[40, 50, 60], [70, 80, 90], [10, 20, 30]]` | yes |
| MBPP/12 | `assert sort_matrix([[100, 200, 300], [400, 500, 600], [700, 800, 900]]) == [[400, 500, 600], [700, 800, 900], [100, 200, 300]]` | yes |
| MBPP/137 | `assert zero_count([0, 1, 2, -1, -5, 6, 0, -3, -2, 3, 4, 6, 8]) == 0.181818` | yes |
| MBPP/412 | `assert remove_odd([1,2,3,4,5,6,7]) == [2,4,6,8]` | yes |
| MBPP/413 | `assert extract_nth_element([('Greyson Fulton', 98, 99), ('Brady Kent', 97, 96), ('Wyatt Knott', 91, 94), ('Beau Turnbull', 94, 98)], 3) == [None, None, None, None]` | yes |
| MBPP/413 | `assert extract_nth_element([('Greyson Fulton', 98, 99), ('Brady Kent', 97, 96), ('Wyatt Knott', 91, 94), ('Beau Turnbull', 94, 98)], 4) == [None, None, None, None]` | yes |
| MBPP/413 | `assert extract_nth_element([('Greyson Fulton', 98, 99), ('Brady Kent', 97, 96), ('Wyatt Knott', 91, 94), ('Beau Turnbull', 94, 98)], 5) == [None, None, None, None]` | yes |
| MBPP/415 | `assert max_Product([-1,-2,-3,-4,-7,-0,-8,-4]) == (-1,-2)` | yes |
