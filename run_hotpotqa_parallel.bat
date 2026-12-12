@echo off
REM HotPotQA, faster: k = 4 (the same search budget as our code runs), 30 questions.
REM Phase 1 (this window, in order): baseline + check filtering. These write the answer checks
REM and the filtered checks to the cache once. Phase 2: the other four runs in parallel windows.
REM Needs OLLAMA_NUM_PARALLEL=4 (set earlier) and qwen2.5:3b. Runs resume if restarted.

cd /d "%~dp0"
set QA=--dataset hotpotqa --n-problems 30 --k 4 --n 3

echo === Phase 1: baseline and check filtering ===
python run.py %QA% --method all --tag hotpot
python run.py %QA% --method lats --tag hotpot_filtered --filter-tests

echo === Phase 2: four runs in parallel windows ===
start "HotPotQA: paper LATS" cmd /k "python run.py %QA% --method lats --tag hotpot_paper --no-checks & echo === done ==="
start "HotPotQA: 1. error reflection" cmd /k "python run.py %QA% --method reflexion,lats --tag hotpot_errref --error-reflection & echo === done ==="
start "HotPotQA: 3. weighted checks" cmd /k "python run.py %QA% --method lats --tag hotpot_weighted --weighted-reward & echo === done ==="
start "HotPotQA: all three" cmd /k "python run.py %QA% --method lats --tag hotpot_all --filter-tests --error-reflection --weighted-reward & echo === done ==="

echo When all four windows say done, run:
echo     python compare_improvements.py --base hotpot
echo     python summarize.py --prefix hotpot
echo     python analyse_checks.py
