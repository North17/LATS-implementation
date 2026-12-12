# Quick demo

Run from this folder in a Windows terminal, with Ollama running. The charts come from the
saved runs, so only steps 1 and 4 call the model.

## 1. LATS live on one problem

Prints each step of the search (select, reflect, expand, evaluate, backpropagate) for
HumanEval/106, then draws the tree it built.

```
python demo.py --id 106 --save
python plot_tree.py results\trees\demo\HumanEval_106.json
start results\trees\demo\HumanEval_106.png
```

Add `--error-reflection` to see improvement 1: look for the `diagnose` lines.

## 2. Baseline vs the paper

```
start results\paper_comparison_hard.png
start results\paper_comparison_mbpp.png
```

## 3. Our improvements vs the baseline

```
start results\improvements_hard.png
start results\improvements_mbpp.png
start results\improvements_hotpot.png
```

## 4. HotPotQA live (needs internet the first time)

```
python demo.py --dataset hotpotqa --id 3
```

## Pausing and resuming long runs

Every finished problem is saved as soon as it is done, so a run can be stopped at any time.

**Pause:** click into each run window and press `Ctrl+C` (answer `Y` if asked). Only the
problem in progress is lost. You can also quit Ollama after that.

**Resume:** start Ollama, then run the same batch file again. Finished problems are skipped.

```
cd /d path\to\LATS-implementation
run_hotpotqa_parallel.bat
```

(`run_improvements_parallel.bat` for the HumanEval/MBPP runs.) Don't start a batch file while
its windows from an earlier start are still open: two windows on the same run save every result
twice.

