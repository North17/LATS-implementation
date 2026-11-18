# LATS on HumanEval with a local model

A small re-implementation of **Language Agent Tree Search** (Zhou et al., ICML 2024) for
code generation, compared with the paper's two baselines, Base LM and Reflexion.
It runs offline on a laptop GPU with [Ollama](https://ollama.com) and `qwen2.5-coder:1.5b`.
It uses the Python standard library only; `matplotlib` is needed only for the charts.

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
```
Runs resume where they stopped. Use a new `--tag` for a new experiment.

## Layout

```
run.py              experiments: base / reflexion / lats -> results/<tag>_<method>.jsonl
demo.py             live trace of one LATS search
summarize.py        results table and chart
compare_paper.py    comparison with the paper's HumanEval numbers
plot_tree.py        draw a saved search tree
lats/search.py      LATS: Node, UCT, select -> reflect -> expand -> evaluate -> backpropagate
lats/baselines.py   Base LM and Reflexion
lats/actions.py     the three LLM calls: first attempt, self-reflection, improved program
lats/prompts.py     prompts adapted from the paper's Appendix F
lats/executor.py    runs programs against tests in a subprocess; hidden-test grading
lats/humaneval.py   dataset, code extraction, internal test generation
lats/llm.py         Ollama client with token counting
data/               HumanEval (164 problems)
cache/              internal tests used in our runs, so results can be reproduced
results/            our runs on HumanEval/100–129, charts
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

## References

- Zhou et al., *Language Agent Tree Search Unifies Reasoning, Acting, and Planning in Language Models*, ICML 2024. [arXiv:2310.04406](https://arxiv.org/abs/2310.04406)
- Official code: [lapisrocks/LanguageAgentTreeSearch](https://github.com/lapisrocks/LanguageAgentTreeSearch)
- HumanEval: Chen et al., 2021, [openai/human-eval](https://github.com/openai/human-eval) (MIT licence)

**Safety:** this executes model-generated code locally in a subprocess with a timeout, as
HumanEval evaluation does. It is not a sandbox.
