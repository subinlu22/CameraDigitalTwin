@echo off
rem SO-ARM101 컨트롤 패널 켜기 (더블클릭). 이미 켜져 있으면 창만 열림
rem 바탕화면에 바로가기로 두고 쓰면 됨. 끄기: 패널 화면의 [패널 종료]
rem (11/25) python is searched in install folders first (long PATH breaks it from desktop/exe)
chcp 65001 >nul
cd /d "%~dp0"

set "PY="
for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*") do if exist "%%~D\python.exe" set "PY=%%~D\python.exe"
if not defined PY for /d %%D in ("%ProgramFiles%\Python3*") do if exist "%%~D\python.exe" set "PY=%%~D\python.exe"
if not defined PY if exist "%WINDIR%\py.exe" set "PY=%WINDIR%\py.exe"
if not defined PY set "PY=python"

start "SO101 panel" /min cmd /k ""%PY%" panel.py || (echo. & echo [panel] failed to start - see the error above & pause)"
