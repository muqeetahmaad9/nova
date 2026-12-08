@echo off
cd /d %~dp0
echo Running Nova with a visible console (shows errors if something goes wrong)...
python main.py
pause
