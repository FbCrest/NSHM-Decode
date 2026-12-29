@echo off
chcp 65001 >nul
echo === NSHM Full Decoder ===
python "%~dp0decode_all.py"
echo.
pause
