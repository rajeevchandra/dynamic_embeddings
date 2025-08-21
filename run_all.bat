@echo off
setlocal ENABLEDELAYEDEXPANSION

REM Resolve this script's directory (trailing backslash included)
set "SCRIPT_DIR=%~dp0"

REM Ensure we're in the project directory
pushd "%SCRIPT_DIR%"

REM Check virtualenv exists
if not exist ".venv\Scripts\activate.bat" (
  echo [error] Virtualenv not found at ".venv\Scripts\activate.bat"
  echo Run setup_venv.bat first, then try run_all.bat again.
  popd
  exit /b 1
)

REM Start API window
start "API :8000" cmd /k ^
  "call "%SCRIPT_DIR%.venv\Scripts\activate.bat" && ^
   uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 --reload"

REM Start UI window
start "UI  :8501" cmd /k ^
  "call "%SCRIPT_DIR%.venv\Scripts\activate.bat" && ^
   streamlit run "%SCRIPT_DIR%frontend\streamlit_app.py" --server.port 8501 --server.address 0.0.0.0"

REM Start Watcher window
start "WATCHER" cmd /k ^
  "call "%SCRIPT_DIR%.venv\Scripts\activate.bat" && ^
   python "%SCRIPT_DIR%watcher.py""

popd
endlocal
