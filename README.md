# LATS with a local model: HumanEval, MBPP and HotPotQA

A small re-implementation of **Language Agent Tree Search** (Zhou et al., ICML 2024) for
code generation, compared with the paper's two baselines, Base LM and Reflexion, and for
multi-hop question answering on HotPotQA ([details](#third-benchmark-hotpotqa)).
It runs offline on a laptop GPU with [Ollama](https://ollama.com) and `qwen2.5-coder:1.5b`.
It uses the Python standard library only; `matplotlib` is needed only for the charts.

NLP course project at BITS Pilani by Marc Stanley and Hansa Mudra.

## Key results

All runs use 30 problems or questions per benchmark, so a difference of one problem is 3.3
points. Read small gaps as trends, not significant results.

- **The baseline reproduces the paper's ordering on HumanEval.** Base LM and Reflexion scored
  53.3% and LATS scored 60.0% (paper, GPT-3.5: Reflexion 68.1, LATS 83.8).
- **Test filtering made LATS cheaper and slightly more accurate on HumanEval.** It cut tokens
  per problem by 34% (13,801 → 9,062) and raised pass@1 from 60.0% to 63.3%. For Reflexion,
  tokens fell 21% and pass@1 rose from 53.3% to 60.0%.
- **The filter did not carry over to MBPP.** Every test it dropped there was really wrong
  (11 of 11), but 39% of the model-written tests were wrong and it caught only 11 of 74.
  LATS went from 53.3% to 50.0%.
- **On HotPotQA, LATS with all three improvements scored highest:** 13/30 exact match,
  against 10/30 for LATS as in the paper and 7/30 for ReAct.

## Project stages

| Stage | What | Status |
|---|---|---|
| 1. Standard implementation | Base LM, Reflexion and LATS as described in the paper (this code) | Done, presented 18 Nov 2026 |
| 2. Improvements (our proposal) | [1. Error-specific reflection](#improvement-1-error-specific-self-reflection), [2. Test filtering](#improvement-2-test-filtering), [3. Weighted tests](#improvement-3-weighted-test-evaluation): each alone and all three together, [compared with the baseline](#comparing-the-improvements) | Done |
| 3. Second benchmark: MBPP | Same methods (and test filtering) on MBPP ([details](#second-benchmark-mbpp)) | Done |
| 4. Third benchmark: HotPotQA | ReAct, Reflexion, LATS with the Wikipedia environment, and the three improvements adapted to question answering ([details](#third-benchmark-hotpotqa)) | Done |

For the live demo commands, see [DEMO.md](DEMO.md).

## Setup

```
ollama pull qwen2.5-coder:1.5b
pip install -r requirements.txt     # matplotlib, for charts only
```
Python 3.10+. Ollama must be running (default `http://localhost:11434`, or set `OLLAMA_HOST`).

## Usage

```
python demo.py --id 106 --save                     # LATS on one problem, printing every step
python plot_tree.py results/trees/demo/HumanEval_106.json

python run.py --method all --start 100 --n-problems 30 --k 4 --n 3 --tag hard
python summarize.py --prefix hard                  # pass@1 / token table and chart
python compare_paper.py --tag hard                 # ours vs the paper's Table 4

python run.py --method all --start 100 --n-problems 30 --k 4 --n 3 --tag hard_filtered --filter-tests
python summarize.py --prefix hard --labels "hard=Tests as written (paper),hard_filtered=Filtered tests (ours)"
python analyse_filter.py                           # were the dropped tests really wrong?

python run.py --dataset mbpp --method all --n-problems 30 --k 4 --n 3 --tag mbpp
python run.py --dataset mbpp --method all --n-problems 30 --k 4 --n 3 --tag mbpp_filtered --filter-tests
python summarize.py --prefix mbpp --labels "mbpp=Tests as written (paper),mbpp_filtered=Filtered tests (ours)"
python compare_paper.py --tag mbpp --n-problems 30  # ours vs the paper's Table 5
python analyse_filter.py --written mbpp --filtered mbpp_filtered --n-problems 30

run_improvements_parallel.bat                      # improvements alone and combined (4 windows)
python compare_improvements.py --base hard         # each improvement vs the baseline

run_hotpotqa_parallel.bat                          # HotPotQA: baselines + improvements
python demo.py --dataset hotpotqa --id 3           # LATS on one question, printing every step
```
Runs resume where they stopped. Use a new `--tag` for a new experiment. The parallel batch
files need `setx OLLAMA_NUM_PARALLEL 4` (then restart Ollama) to actually run side by side.

## Layout

```
run.py              experiments: base / reflexion / lats -> results/runs/<tag>_<method>.jsonl
demo.py             live trace of one LATS search
DEMO.md             commands for a quick live demo
summarize.py        results table and chart
compare_paper.py    comparison with the paper's numbers (HumanEval Table 4, MBPP Table 5)
analyse_filter.py   checks the test filter against the benchmark's reference solutions
compare_improvements.py  each improvement, and all three, vs the baseline: table + chart
run_improvements_parallel.bat  HumanEval + MBPP improvement runs, in 4 parallel windows
run_hotpotqa_parallel.bat      HotPotQA runs: baseline and filtering, then 4 parallel windows
get_hotpotqa.py     downloads the HotPotQA dev set from Hugging Face
analyse_checks.py   HotPotQA: checks the answer checks and their filter against the gold answers
plot_tree.py        draw a saved search tree
lats/search.py      LATS: Node, UCT, select -> reflect -> expand -> evaluate -> backpropagate
lats/baselines.py   Base LM and Reflexion
lats/diagnose.py    improvement 1: sorts test failures into error categories with hints
lats/filtering.py   improvement 2: drop internal tests that are probably wrong
lats/reward.py      reward from the internal tests; improvement 3: weighted tests
lats/actions.py     the three LLM calls: first attempt, self-reflection, improved program
lats/prompts.py     prompts adapted from the paper's Appendix F
lats/executor.py    runs programs against tests in a subprocess; hidden-test grading
lats/humaneval.py   dataset, code extraction, internal test generation
lats/mbpp.py        MBPP problems converted to the HumanEval format
lats/llm.py         Ollama client with token counting (chat, and plain completion for HotPotQA)
lats/hotpotqa.py    HotPotQA data, Wikipedia Search/Lookup/Finish environment, exact match
lats/qa_search.py   LATS for HotPotQA (with the simulation step)
lats/qa_baselines.py  ReAct and Reflexion for HotPotQA
lats/qa_actions.py  HotPotQA LLM calls: propose steps, value function, reflection, closed-book answer
lats/qa_prompts.py  HotPotQA prompts (few-shot ReAct, value, reflection, answer checks)
lats/answer_checks.py  HotPotQA internal answer checks; improvement 2 for them
data/               HumanEval (164 problems), MBPP sanitized (427; we use the 257 test problems)
                    and the HotPotQA dev set (7,405 questions)
cache/              internal tests used in our runs, so results can be reproduced
results/            charts and tables; results/runs/ has one .jsonl per run (one row per problem)
```

## How it maps to the paper

| Paper | Here |
|---|---|
| Node | one candidate program |
| Action | write a full new program (terminal, so no simulation step) |
| Observation | which internal tests pass or fail, with outputs on failures |
| Reward | fraction of internal tests passed |
| Selection | `UCT = V + w·sqrt(ln N(parent) / N)`, `w = 1` |
| Reflection | the model explains why the selected program fails |
| Expansion | sample `n` improved programs |
| Backpropagation | `V ← (V·(N−1) + r) / N` up to the root |
| Final answer | best internal pass rate (ties: shallowest node), graded on hidden tests (pass@1) |

Internal tests are 6 model-written asserts plus the docstring examples. They are generated
once and cached, so every method sees the same tests. Hidden tests are used only to grade the
final answer.

## Results

HumanEval/100–129, `qwen2.5-coder:1.5b`, k = 4, n = 3 (paper: k = 8, n = 5):

| Method | pass@1 | Tokens / problem |
|---|---|---|
| Base LM | 16/30 (53.3%) | 443 |
| Reflexion | 16/30 (53.3%) | 6,912 |
| LATS | 18/30 (60.0%) | 13,801 |

This is the same ordering as the paper (GPT-3.5: Reflexion 68.1, LATS 83.8). With 30 problems
the gap is a trend, not a significant result. Search is sampled, so reruns can differ slightly.

## Improvement 1: error-specific self-reflection

**Problem.** The paper's reflection step shows the model the failed tests as one flat list
and asks why the program is wrong. A small model often gives a vague answer ("the logic is
incorrect") that doesn't point at the actual bug.

**Change** (`lats/diagnose.py`, `--error-reflection`). Before reflecting, each failed test is
sorted into a category, and an `[error analysis]` block with a concrete hint is added to the
reflection prompt:

| Category | Detected when | Hint (examples) |
|---|---|---|
| Syntax | the code does not compile | fix the syntax first |
| Runtime | a test raises an exception | `IndexError` → check bounds and empty inputs; `ZeroDivisionError` → guard divisors; `NameError` → missing import |
| Timeout | a test does not finish | infinite loop or runaway recursion |
| Logical | the code runs but returns the wrong value | shows returned vs expected value |
| Edge case (tag) | the failing input is empty, zero, negative, a single element, has duplicates or is None, and the error is specific to it | handle these special inputs |

Reflexion uses the same reflection step, so it gets the change too. No extra LLM calls.
Every run (with or without the flag) records how often each category occurs, so we can also
report *why* programs fail.

## Improvement 2: test filtering

**Problem.** In the paper's programming setup, the agent only gets feedback from tests the
model writes itself. A 1.5B model often writes asserts with the wrong expected value. Checked
against HumanEval's reference solutions, 35 of our 178 internal tests (20%) were wrong, and
11 of the 16 problems Base LM solved correctly failed at least one internal test. So the
search was told that correct code was broken. Reflexion and LATS then spent their budget
"fixing" it, sometimes replacing a correct program (HumanEval/115: a test expects 10, the
right answer is 8).

**Fix** (`lats/filtering.py`, `run.py --filter-tests`). Before the search, each model-written
test is checked. Docstring examples are trusted and never dropped. A model-written test is dropped if:

1. **Contradiction:** it calls the function with the same arguments as a docstring example
   but expects a different answer.
2. **Consensus** (as in CodeT, Chen et al., 2022): we sample 3 extra solutions; if none of
   them passes the test while at least one passes most (≥ 60%) of the other tests, the test
   is probably wrong.

The filtered tests are cached, so every method uses the same ones. The filter costs about
1,300 tokens per problem, charged to Reflexion and LATS. Base LM never uses the internal tests,
so it isn't charged.

**Results** (same 30 problems, model and settings as above; pass@1 on hidden tests):

| Method | Tests as written | Filtered tests | Tokens / problem (written → filtered) |
|---|---|---|---|
| Base LM | 16/30 (53.3%) | 16/30 (53.3%) | 443 → 443 |
| Reflexion | 16/30 (53.3%) | 18/30 (60.0%) | 6,912 → 5,470 |
| LATS | 18/30 (60.0%) | 19/30 (63.3%) | 13,801 → 9,062 |

![Results with and without test filtering](results/summary_hard.png)

- Filtering made Reflexion and LATS **more accurate and cheaper**: with fewer false failures,
  more problems stop early.
- The filter dropped 31 tests: 23 were really wrong (74%) and 8 were correct. Wrong tests
  left: 12, down from 35. All 31 drops came from the consensus rule.
- Correct first attempts flagged as broken: 11 of 16 before filtering, 3 after.
- Per problem: Reflexion fixed HumanEval/109 and /115 and broke none. LATS fixed /109 and
  /129 but lost /126.
- Full breakdown, including every dropped test: [results/filter_analysis.md](results/filter_analysis.md).

**Caveats.** 30 problems: gains of two or three problems are a trend, not a significant
result. One correct test was dropped for HumanEval/102 because `docstring_tests()` does not
recognise examples written as `f(x) = y`, so that example wasn't protected.

## Improvement 3: weighted test evaluation

**Problem.** The paper's reward counts every internal test equally, but provided tests
(docstring examples, or the shown MBPP example) are written by the problem author, while
model-written tests are often wrong (20% of ours on HumanEval).

**Change** (`lats/reward.py`, `--weighted-reward`, `--doc-weight 3`):

    reward(P) = Σ wᵢ · I(P, Tᵢ) / Σ wᵢ        I(P, Tᵢ) = 1 if program P passes test Tᵢ

with wᵢ = 3 for provided tests and 1 for model-written tests. A program that passes every
test still scores 1.0, so early stopping is unchanged; a program that only fails model-written
tests now scores higher than one that fails a provided test. Applies to Reflexion and LATS.

Unlike filtering, no test is removed: suspicious tests just count for less. (An earlier
experiment in our dev folder gave docstring tests a fixed 60% share instead; it scored LATS
18/30, below filtering. That was a different formula, so we test the proposal's version here.)

## Comparing the improvements

Each improvement is run on its own, and then all three together, with the same problems,
model and settings as the baseline (k = 4, n = 3), for Reflexion and LATS:

| Run tag | Improvements |
|---|---|
| `hard` / `mbpp` | none: the baseline (paper) |
| `hard_errref` / `mbpp_errref` | 1. Error-specific reflection |
| `hard_filtered` / `mbpp_filtered` | 2. Test filtering |
| `hard_weighted` / `mbpp_weighted` | 3. Weighted tests |
| `hard_all` / `mbpp_all` | 1 + 2 + 3 (filtering first, then the weights apply to the tests left) |

`run_improvements_parallel.bat` runs them all; `compare_improvements.py` writes
`results/improvements_hard.md/.png` and `results/improvements_mbpp.md/.png`: pass@1, change
vs the baseline, problems fixed and broken, tokens, and the failure categories.

**Results** (pass@1 on hidden tests; tokens per problem in brackets):

| Configuration | HumanEval Reflexion | HumanEval LATS | MBPP Reflexion | MBPP LATS |
|---|---|---|---|---|
| Baseline (paper) | 53.3% (6,912) | 60.0% (13,801) | 50.0% (6,557) | 53.3% (12,023) |
| 1. Error-specific reflection | 56.7% (7,631) | 60.0% (16,004) | 50.0% (7,768) | 56.7% (14,485) |
| 2. Test filtering | **60.0%** (5,470) | **63.3%** (9,062) | 46.7% (5,868) | 50.0% (11,573) |
| 3. Weighted tests | **60.0%** (6,973) | 60.0% (14,361) | **53.3%** (6,165) | 50.0% (12,715) |
| All three | 53.3% (6,588) | 56.7% (9,987) | 50.0% (7,040) | **56.7%** (12,798) |

![Improvements on HumanEval](results/improvements_hard.png)

- **Test filtering is the clearest win on HumanEval:** it is the only change that is both
  more accurate and cheaper for both methods.
- **Error-specific reflection costs 10–20% more tokens** (longer reflection prompts) and helps
  at most one problem. Over 80% of failures were logical errors, where the category adds little.
- **Combining all three did not add up:** on HumanEval it was worse than filtering alone. On
  MBPP, LATS with all three tied the best score.
- Problem-level details (which problems each change fixed or broke) and failure categories:
  [results/improvements_hard.md](results/improvements_hard.md),
  [results/improvements_mbpp.md](results/improvements_mbpp.md).

## Second benchmark: MBPP

The paper also evaluates on MBPP (Table 5). We run the same three methods, with and without
test filtering, to check whether our results and our improvement carry over.

**How MBPP problems are fed in** (`lats/mbpp.py`). An MBPP problem is a one-sentence
description, a reference solution and three asserts. We turn each one into a
HumanEval-style problem, so the search, the baselines, the grader and the filter are unchanged:

- **Prompt:** the function's `def` line (name and arguments taken from the reference
  solution) with a docstring holding the description and **one example**, the first of the
  three tests. One-sentence descriptions often leave the output format open (list, tuple or
  set?); the example pins it down.
- **Trusted test:** that example plays the role of HumanEval's docstring examples, so the
  filter never drops it and can use it for its contradiction rule.
- **Hidden tests:** all three asserts, used once to grade the final answer.

Because the example is also one of the three graded tests, our MBPP scores are not directly
comparable to setups that show no test. We state this when reporting.

**Problems.** The sanitized MBPP test split (task ids 11–510, 257 problems), in a fixed
random order (seed 0). `--start 0 --n-problems 30` is therefore a reproducible random sample
of 30, the same size as our HumanEval set. All 257 reference solutions pass their hidden tests
through our grader. (The baseline runs `mbpp` and the first filtered run covered 50 problems;
all comparisons use the first 30, which are the same 30 problems.)

**Paper numbers (GPT-3.5, pass@1):** CoT 54.9, Reflexion 70.0, LATS 81.1.

**Our results** (30 problems):

| Method | pass@1 | Tokens / problem | Paper (GPT-3.5) |
|---|---|---|---|
| Base LM | 16/30 (53.3%) | 261 | 54.9 (CoT) |
| Reflexion | 15/30 (50.0%) | 6,557 | 70.0 |
| LATS | 16/30 (53.3%) | 12,023 | 81.1 |

With a 1.5B model, neither search method beats a single attempt on MBPP. One likely reason is
test quality: 74 of the 188 model-written tests (39%) were wrong, against 20% on HumanEval, so
the search is guided by bad feedback more often. Test filtering was precise here (all 11
dropped tests were really wrong) but caught too few to change the outcome. Details:
[results/filter_analysis_mbpp_filtered.md](results/filter_analysis_mbpp_filtered.md).

## Third benchmark: HotPotQA

The paper's main reasoning benchmark: multi-hop questions answered by searching Wikipedia
(ReAct actions `Search[entity]`, `Lookup[keyword]`, `Finish[answer]`). Ported from
Hansa's Colab notebook. Model `qwen2.5:3b` (code models are a poor fit), k = 4 trajectories
(the same budget as our code runs; the paper uses more),
n = 3, depth 5, 30 questions from the dev set in a fixed random order.

**Setting (as in the paper): oracle.** When the agent calls `Finish`, the environment says
whether the answer is right (exact match). Every method gets the same k trajectories, and the
score is exact match (EM). `base` is ReAct: one greedy trajectory.

**How LATS differs from the programming version** (`lats/qa_search.py`): actions are steps,
not whole programs, so each iteration *simulates* to the end of a trajectory. Value of a new
node, as in the paper: `V = λ·LM + (1−λ)·SC`, λ = 0.5. LM = the model's verdict on the step
(P(good) + 0.5·P(maybe), from Ollama's log probabilities; older Ollama versions without log
probabilities fall back to the generated word). SC = how many of the n samples chose that action.

**Internal answer checks: the "tests" of HotPotQA** (`lats/answer_checks.py`). Our
improvements 2 and 3 are about tests, and HotPotQA has none, so we give it the same structure.
A check is a small rule the answer must pass, checked by code like an assert (`YES_NO`,
`NUMBER`, `YEAR`, `DATE`, `ONE_OF[a | b]`, `CONTAINS[word]`, `NOT[text]`, `MAX_WORDS[n]`,
`CAPITALISED`).

- *Trusted checks* (the docstring examples) are read off the question by code:
  "…, A or B?" → `ONE_OF[A | B]`, "Were …?" → `YES_NO`, "How many" → `NUMBER`.
- *Model-written checks* (the model-written asserts): the model writes up to 4.
- In LATS, a node that proposes an answer gets `V = (1−μ)·V + μ·checks`, μ = 0.5. The oracle
  still decides success. `--no-checks` (tag `hotpot_paper`) runs LATS exactly as in the paper.

**The improvements on HotPotQA** (same flags):

| Flag | Improvement | HotPotQA version |
|---|---|---|
| `--error-reflection` | 1 | each failed trajectory is classified (`invalid_action`, `search_miss`, `lookup_miss`, `loop`, `ungrounded_answer`, `answer_format`, `wrong_answer`, `step_limit`; `lats/diagnose.py`) and the diagnosis and a hint go into the reflection prompt. Reflexion and LATS |
| `--filter-tests` | 2 | the same two rules on model-written checks: contradiction with a trusted check; consensus over 3 sampled closed-book answers (≥ 60%). LATS only |
| `--weighted-reward` | 3 | `Σ wᵢ·passᵢ / Σ wᵢ`, trusted checks w = 3 (`reward.check_score`). LATS only |

Reflexion here gets the oracle after every attempt and never ranks answers, so improvements 2
and 3 do not apply to it. `analyse_checks.py` measures, with the gold answers, how many checks
were wrong and how many of the dropped ones really were.

**Caveats.** Wikipedia pages are fetched live on the first run and cached (`cache/wiki.json`),
so rerunning gives the same pages. Hansa's notebook (Hugging Face, Colab T4) sampled a
different set of 30 questions and counted tokens differently (prompt counted once for n samples),
so its numbers are not comparable with these.

To check whether your Ollama returns log probabilities (otherwise the fallback is used):
`python -c "from lats.llm import LLM; print(LLM('qwen2.5:3b').complete('Verdict:', max_tokens=1, top_logprobs=3)[1])"`
(prints a list if supported, `None` if not).

**Results** (30 questions, `qwen2.5:3b`, exact match with the oracle):

| Method | EM | Tokens / question |
|---|---|---|
| ReAct (base, one trajectory) | 7/30 (23.3%) | 2,585 |
| Reflexion | 11/30 (36.7%) | 10,450 |
| Reflexion + 1. error-specific reflection | 12/30 (40.0%) | 10,255 |
| LATS as in the paper (no answer checks) | 10/30 (33.3%) | 29,054 |
| LATS + answer checks (our baseline) | 11/30 (36.7%) | 27,692 |
| + 1. error-specific reflection | 8/30 (26.7%) | 30,664 |
| + 2. check filtering | 9/30 (30.0%) | 28,956 |
| + 3. weighted checks | 9/30 (30.0%) | 27,886 |
| + all three | 13/30 (43.3%) | 27,921 |

- Search helps on this benchmark: Reflexion and LATS both beat one ReAct trajectory (7/30).
- LATS with all three improvements scored highest (13/30). Each improvement on its own scored
  *below* the answer-check baseline, so this is a combined effect at best, and with 30
  questions it is within noise.
- LATS uses about 2.7× the tokens of Reflexion here for a similar score.
- Check filtering was precise (14 of the 15 dropped checks were really wrong), but 40% of the
  model-written checks were wrong and 18 wrong ones were left. Details:
  [results/check_analysis.md](results/check_analysis.md),
  [results/improvements_hotpot.md](results/improvements_hotpot.md).

![Improvements on HotPotQA](results/improvements_hotpot.png)

To rerun: `run_hotpotqa_parallel.bat` (baseline and filtering first, then the other four runs
in parallel windows).
If the original dataset server is down, `python get_hotpotqa.py` downloads the dev set from Hugging Face.

## References

- Zhou et al., *Language Agent Tree Search Unifies Reasoning, Acting, and Planning in Language Models*, ICML 2024. [arXiv:2310.04406](https://arxiv.org/abs/2310.04406)
- Official code: [lapisrocks/LanguageAgentTreeSearch](https://github.com/lapisrocks/LanguageAgentTreeSearch)
- CodeT: Chen et al., *CodeT: Code Generation with Generated Tests*, 2022. [arXiv:2207.10397](https://arxiv.org/abs/2207.10397)
- HumanEval: Chen et al., 2021, [openai/human-eval](https://github.com/openai/human-eval) (MIT licence)
- HotPotQA: Yang et al., *HotpotQA: A Dataset for Diverse, Explainable Multi-hop Question Answering*, EMNLP 2018. [arXiv:1809.09600](https://arxiv.org/abs/1809.09600) (CC BY-SA 4.0)
- ReAct: Yao et al., *ReAct: Synergizing Reasoning and Acting in Language Models*, ICLR 2023. [arXiv:2210.03629](https://arxiv.org/abs/2210.03629)
- MBPP: Austin et al., *Program Synthesis with Large Language Models*, 2021. [arXiv:2108.07732](https://arxiv.org/abs/2108.07732). Data: [google-research/mbpp](https://github.com/google-research/google-research/tree/master/mbpp) (CC BY 4.0)

**Safety:** this executes model-generated code locally in a subprocess with a timeout, as
HumanEval evaluation does. It is not a sandbox.
