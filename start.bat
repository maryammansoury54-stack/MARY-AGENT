@echo off
chcp 65001 >nul
cd /d "%~dp0"

if not exist .venv (
  echo Setting up Mary for the first time...
  python -m venv .venv
  .venv\Scripts\python -m pip install -q -r requirements.txt
)

if not exist .env (
  copy .env.example .env >nul
  echo Fill in ANTHROPIC_API_KEY (or OPENAI_API_KEY) in .env, save it, and run start.bat again.
  notepad .env
  exit /b
)

.venv\Scripts\python run.py
pause
