@echo off
cd /d "%~dp0.."
if exist output\kiwoom\dashboard.html (start "" output\kiwoom\dashboard.html) else (echo Waiting for the first scheduled run. & pause)
