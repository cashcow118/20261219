@echo off
cd /d "%~dp0.."
if exist output\dashboard.html (start "" output\dashboard.html) else (echo Waiting for the first scheduled run. & pause)
