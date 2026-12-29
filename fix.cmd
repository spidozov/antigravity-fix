@echo off
setlocal EnableExtensions
chcp 65001 >nul 2>nul
title Antigravity Fix
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"
set "HERE=%~dp0"
set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY (
  where python >nul 2>nul && set "PY=python"
)
if not defined PY (
  echo [fix] Python 3 not found in PATH. Install Python 3.10 or newer and retry.
  if not defined AG_FIX_NOPAUSE pause
  exit /b 9009
)
%PY% "%HERE%fix.py" %*
set "RC=%errorlevel%"
if not defined AG_FIX_NOPAUSE (
  if "%~1"=="" if not "%RC%"=="0" pause
)
exit /b %RC%
