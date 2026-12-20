@echo off
rem Run the BR bot on Windows. First run creates .venv and installs dependencies.
cd /d "%~dp0\.."
if not exist .env (
  echo No .env file. Copy .env.example to .env and fill it in.
  pause
  exit /b 1
)
if not exist .venv (
  py -3.12 -m venv .venv 2>nul || python -m venv .venv
  .venv\Scripts\python -m pip install --upgrade pip
  .venv\Scripts\python -m pip install -r br_agent\requirements.txt
)
.venv\Scripts\python -m br_agent.bot
pause
