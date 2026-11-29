@echo off
setlocal
cd /d "%~dp0"
set "PY_BIN=.venv\Scripts\python.exe"
if not exist "%PY_BIN%" set "PY_BIN=python"
echo ===========================================================================
echo  CHAY FULL SDLC GOVERNANCE LABORATORY (CHUAN MUHAMMAD AWAIS 2026)
echo ===========================================================================
"%PY_BIN%" -m sdlc_engine.cli --mode single --stories-file "%~dp0input-mau\input_user_stories_mau.json" --governance STRICT
echo.
echo [BAO CAO MARKDOWN DA DUOC XUAT TAI:]
echo %~dp0output\BAO_CAO_SDLC_DELIVERABLES.md
echo.
pause
