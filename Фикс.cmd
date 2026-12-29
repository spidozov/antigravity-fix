@echo off
rem Alias: "Фикс" -> fix.cmd
call "%~dp0fix.cmd" %*
exit /b %errorlevel%
