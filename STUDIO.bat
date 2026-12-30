@echo off
rem Starts Reel Studio. The first start installs everything into the "runtime" folder here.
rem An assistant can add a command, for example: STUDIO.bat sample
setlocal EnableExtensions
cd /d "%~dp0"
title Reel Studio
set "UV_VERSION=0.11.32"
set "UV_PYTHON_INSTALL_DIR=%CD%\runtime\python"
set "UV_CACHE_DIR=%CD%\runtime\cache"
set "UV_PYTHON_PREFERENCE=only-managed"
set "UV_HTTP_TIMEOUT=300"
set "UV_NO_CONFIG=1"
set "PYTHONUTF8=1"
set "PYTHONPATH="
set "PYTHONHOME="
if not exist "runtime" mkdir "runtime"
if exist "runtime\uv.exe" goto python
echo.
echo   First start: installing Reel Studio. This takes a few minutes.
echo.
curl.exe -L --fail --retry 5 -o "runtime\uv.zip" "https://github.com/astral-sh/uv/releases/download/%UV_VERSION%/uv-x86_64-pc-windows-msvc.zip"
if errorlevel 1 goto offline
tar.exe -xf "runtime\uv.zip" -C "runtime"
if errorlevel 1 goto offline
del "runtime\uv.zip"
if not exist "runtime\uv.exe" goto offline
:python
if exist "runtime\env\Scripts\python.exe" goto packages
"runtime\uv.exe" venv -q --python 3.11 "runtime\env"
if errorlevel 1 goto offline
:packages
"runtime\uv.exe" pip install -q --python "runtime\env\Scripts\python.exe" -r "requirements.txt"
if errorlevel 1 goto offline
"runtime\env\Scripts\python.exe" -m studio %*
set "RESULT=%ERRORLEVEL%"
if "%~1"=="" if not "%RESULT%"=="0" pause
exit /b %RESULT%
:offline
echo.
echo   The installation could not finish. Check the internet connection and run STUDIO again.
echo   It continues where it stopped.
if "%~1"=="" pause
exit /b 1
