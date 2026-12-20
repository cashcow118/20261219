@echo off
cd /d "%~dp0.."
python -m venv .venv || goto fail
.venv\Scripts\python -m pip install -e . || goto fail
.venv\Scripts\python examples\make_demo.py data\demo || goto fail
.venv\Scripts\python -m kstock_lab.cli --data data/demo --as-of 2026-12-18T19:00:00+09:00 --mode demo --output output/demo.json || goto fail
.venv\Scripts\python -m kstock_lab.live --demo || goto fail
start "" output\demo.html
exit /b 0
:fail
pause
exit /b 1
