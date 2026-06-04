@echo off
cd /d "%~dp0\src"
powershell -Command "Start-Process python -ArgumentList 'server.py --enhanced' -Verb RunAs"
