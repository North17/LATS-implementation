@echo off
REM Faster version of run_improvements.bat: four windows run at the same time, sharing the GPU.
REM Set OLLAMA_NUM_PARALLEL=4 for Ollama first (see README), or the windows just take turns.
REM Stop any other run.py first. Each window resumes where it left off if restarted.
REM When all four windows say "done", run:
REM     python compare_improvements.py --base hard
REM     python compare_improvements.py --base mbpp

cd /d "%~dp0"
set C=--method reflexion,lats --k 4 --n 3

start "A: HumanEval errref + all" cmd /k "python run.py %C% --start 100 --n-problems 30 --tag hard_errref --error-reflection & python run.py %C% --start 100 --n-problems 30 --tag hard_all --filter-tests --error-reflection --weighted-reward & echo === Window A done ==="
start "B: HumanEval weighted + MBPP filtered" cmd /k "python run.py %C% --start 100 --n-problems 30 --tag hard_weighted --weighted-reward & python run.py --method all --k 4 --n 3 --dataset mbpp --n-problems 30 --tag mbpp_filtered --filter-tests & echo === Window B done ==="
start "C: MBPP errref + all" cmd /k "python run.py %C% --dataset mbpp --n-problems 30 --tag mbpp_errref --error-reflection & python run.py %C% --dataset mbpp --n-problems 30 --tag mbpp_all --filter-tests --error-reflection --weighted-reward & echo === Window C done ==="
start "D: MBPP weighted" cmd /k "python run.py %C% --dataset mbpp --n-problems 30 --tag mbpp_weighted --weighted-reward & echo === Window D done ==="
