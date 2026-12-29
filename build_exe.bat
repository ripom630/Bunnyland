@echo off
REM Build Bunnyland as a single Windows .exe with PyInstaller.
REM Run this on Windows, in this folder, with Python 3.12 installed.
REM Output: dist\Bunnyland.exe
setlocal
python --version || (echo Python not found. Install Python 3.12 from python.org and tick "Add python to PATH". & pause & exit /b 1)
pip install -r requirements.txt
pyinstaller --noconfirm --clean --onefile --windowed --name Bunnyland ^
  --hidden-import winrt.windows.media.control ^
  --hidden-import winrt.windows.storage.streams ^
  --hidden-import winrt.windows.foundation ^
  main.py
echo.
echo Built: dist\Bunnyland.exe
echo First run: Windows SmartScreen will warn because the exe is
echo unsigned (no paid certificate). Choose "More info" then "Run anyway".
pause
