@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  py -3.12 -m venv .venv
  if errorlevel 1 goto failed
)
".venv\Scripts\python.exe" -c "import streamlit as st; assert st.__version__=='1.69.0'" >nul 2>&1
if errorlevel 1 (
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
  if errorlevel 1 goto failed
)
if not exist "private_inbox" mkdir "private_inbox"
if errorlevel 1 goto failed
set "NIFTY_LOCAL_INBOX=1"
echo The local app checks private_inbox every 30 seconds while open.
".venv\Scripts\python.exe" -m streamlit run NiftyChain.py --server.address=127.0.0.1
if errorlevel 1 goto failed
exit /b 0
:failed
echo Check Python 3.12, the internet connection for first install, and write access to this folder.
pause
exit /b 1
