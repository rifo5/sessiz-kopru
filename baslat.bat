@echo off
chcp 65001 >nul 2>&1

echo =====================================
echo   KlaraBridge Baslatiliyor...
echo =====================================
echo.

set "SCRIPT_DIR=%~dp0"
set "BACKEND_DIR=%SCRIPT_DIR%backend"

if not exist "%BACKEND_DIR%\main.py" (
    echo HATA: backend\main.py bulunamadi!
    echo Klasor: %BACKEND_DIR%
    pause
    exit /b 1
)

echo [1/2] Bagimliliklar yukleniyor...
cd /d "%BACKEND_DIR%"
python -m pip install -r requirements.txt -q

echo.
echo [2/2] Sunucu baslatiliyor...
echo.
echo    Tarayicinizda acin: http://localhost:8000
echo    Durdurmak icin: Ctrl+C
echo.

start "" "http://localhost:8000"
python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload

pause
