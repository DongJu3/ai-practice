@echo off
chcp 65001 > nul
REM Run from this folder no matter where the .bat was launched (path fix after moving into desktop_version)
cd /d "%~dp0"
echo 필요한 라이브러리를 설치하는 중...
pip install tensorflow pillow numpy -q
echo.
echo 프로그램을 실행합니다...
python handwriting_recognition.py
pause
