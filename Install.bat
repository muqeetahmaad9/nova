@echo off
cd /d %~dp0
echo Installing Nova's packages... (this takes a few minutes)
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
echo.
echo Done! Now double-click "Start Nova.bat"
pause
