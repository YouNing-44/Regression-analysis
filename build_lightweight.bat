@echo off
title Linear Regression App Compiler (Lightweight)
echo =======================================================
echo     Linear Regression App Compiler (Lightweight - RapidOCR)
echo =======================================================
echo.

cd /d "%~dp0"

echo [1/3] Ensuring icon exists...
if not exist "app_icon.ico" (
    echo Icon not found, generating icon first...
    .\venv\Scripts\python.exe generate_icon.py
) else (
    echo Icon found!
)
echo.

echo [2/3] Compiling application via PyInstaller...
echo Excluding torch, torchvision, easyocr to keep size around 120MB...
echo.

.\venv\Scripts\python.exe -m PyInstaller --clean --noconfirm --onefile --windowed --exclude-module=torch --exclude-module=torchvision --exclude-module=easyocr --collect-all rapidocr_onnxruntime --icon=app_icon.ico --name="Regression analysis" main.py



if %ERRORLEVEL% NEQ 0 (
    echo.
    echo ERROR: PyInstaller compilation failed!
    pause
    exit /b %ERRORLEVEL%
)

echo.
echo [3/3] Build completed successfully!
echo Standalone executable is located at:
echo %CD%\dist\Regression analysis.exe
echo.
echo Cleaning up temporary spec file...
del /q "Regression analysis.spec"
echo Done!
pause
