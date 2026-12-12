# Test filtering: analysis (30 problems, runs 'hard' vs 'hard_filtered')

## Results

| Method | Tests as written | Filtered tests | Fixed | Broken | Tokens/problem (written → filtered) |
|---|---|---|---|---|---|
| Base LM | 16/30 (53.3%) | 16/30 (53.3%) | 0 | 0 | 443 → 443 |
| Reflexion | 16/30 (53.3%) | 18/30 (60.0%) | 2 | 0 | 6,912 → 5,470 |
| LATS | 18/30 (60.0%) | 19/30 (63.3%) | 2 | 1 | 13,801 → 9,062 |

Fixed / Broken: problems solved only with filtering / only without it.
Filtered token figures include the filter's own cost (not charged to Base LM, which never uses the internal tests).

- Reflexion: fixed HumanEval/109, HumanEval/115; broken none
- LATS: fixed HumanEval/109, HumanEval/129; broken HumanEval/126

## Test quality (checked against the reference solution)

- Internal tests before filtering: 178, of which 35 wrong (20%).
- Dropped by the filter: 31, of which 23 wrong (74%) and 8 correct.
- Wrong tests left after filtering: 12 (was 35).
- Correct first attempts (Base LM) that failed at least one internal test: 11 of 16 before filtering, 3 after.

## Dropped tests

| Problem | Test | Really wrong? |
|---|---|---|
| HumanEval/101 | `assert words_string("No, commas, or spaces") == ["No", "commas", "or", "spaces"]` | **no** |
| HumanEval/102 | `assert choose_num(12, 15) == 14` | **no** |
| HumanEval/104 | `assert unique_digits([123, 456, 789, 101]) == [1, 3, 5, 7, 9]` | yes |
| HumanEval/104 | `assert unique_digits([111, 222, 333, 444]) == [1, 2, 3, 4]` | yes |
| HumanEval/104 | `assert unique_digits([10, 20, 30, 40]) == [1, 2, 3, 4]` | yes |
| HumanEval/105 | `assert by_length([10, 20, 30]) == ['Ten', 'Twenty', 'Thirty']` | yes |
| HumanEval/107 | `assert even_odd_palindrome(1) == (1, 0)` | yes |
| HumanEval/107 | `assert even_odd_palindrome(10) == (5, 5)` | yes |
| HumanEval/107 | `assert even_odd_palindrome(15) == (7, 8)` | yes |
| HumanEval/108 | `assert count_nums([-10, -20, -30]) == 0` | **no** |
| HumanEval/108 | `assert count_nums([-1, -2, -3]) == 0` | **no** |
| HumanEval/109 | `assert move_one_ball([3, 4, 5, 1, 2]) == True` | **no** |
| HumanEval/109 | `assert move_one_ball([5, 4, 3, 2, 1]) == True` | yes |
| HumanEval/112 | `assert reverse_delete("world", "o") == ('wrd', False)` | yes |
| HumanEval/114 | `assert minSubArraySum([-1, -2, -3, -4, -5, -6]) == -15` | yes |
| HumanEval/115 | `assert max_fill([[1,1,1,1], [1,1,1,1], [1,1,1,1], [1,1,1,1]], 3) == 10` | yes |
| HumanEval/115 | `assert max_fill([[1,1,1,1], [1,1,1,1], [1,1,1,1], [1,1,1,1]], 4) == 10` | yes |
| HumanEval/117 | `assert select_words("Quick brown fox jumps over the lazy dog", 5) == ["brown", "fox", "jumps", "over", "lazy"]` | yes |
| HumanEval/118 | `assert get_closest_vowel("rhythm") == "u"` | yes |
| HumanEval/118 | `assert get_closest_vowel("sky") == "u"` | yes |
| HumanEval/119 | `assert match_parens(['(', '(']) == 'Yes'` | yes |
| HumanEval/119 | `assert match_parens([')', '(']) == 'No'` | yes |
| HumanEval/120 | `assert maximum([-4, -3, 5], 2) == [-4, -3]` | yes |
| HumanEval/126 | `assert is_sorted([1, 2, 2, 2, 2, 2, 3, 4]) == False` | **no** |
| HumanEval/126 | `assert is_sorted([1, 2, 2, 2, 2, 2, 2, 2, 3, 4]) == False` | **no** |
| HumanEval/126 | `assert is_sorted([1, 2, 2, 2, 2, 2, 2, 2, 2, 2, 3, 4]) == False` | **no** |
| HumanEval/128 | `assert prod_signs([1, -1, 1, -1]) == 0` | yes |
| HumanEval/128 | `assert prod_signs([-1, -1, -1, -1]) == -4` | yes |
| HumanEval/129 | `assert minPath([[1,2,3], [4,5,6], [7,8,9]], 4) == [1, 2, 3, 1]` | yes |
| HumanEval/129 | `assert minPath([[1,2,3], [4,5,6], [7,8,9]], 5) == [1, 2, 3, 1, 2]` | yes |
| HumanEval/129 | `assert minPath([[1,2,3], [4,5,6], [7,8,9]], 6) == [1, 2, 3, 1, 2, 3]` | yes |
