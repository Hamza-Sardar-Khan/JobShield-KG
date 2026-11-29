@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto ready
where py >nul 2>nul
if errorlevel 1 goto needpython
py -3.12 -m venv .venv 2>nul
if not exist ".venv\Scripts\python.exe" py -3.11 -m venv .venv
if not exist ".venv\Scripts\python.exe" goto needpython
:ready
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto installerror
".venv\Scripts\python.exe" -m scripts.fetch_model
if errorlevel 1 goto fetcherror
".venv\Scripts\python.exe" -m streamlit run app.py
if errorlevel 1 goto failed
exit /b 0
:needpython
echo Install 64-bit Python 3.12 or 3.11 with the Windows py launcher, then run again.
goto failed
:installerror
echo Read the Windows prerequisites in README.md. A C++ build may require the Visual Studio Desktop development with C++ workload and a Windows SDK.
goto failed
:fetcherror
echo Check the Internet connection for the one-time model download and available disk space, then run again.
:failed
pause
exit /b 1
