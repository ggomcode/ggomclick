@echo off
echo ===================================================
echo   GgomClick Fail-Proof Standalone Compiler
echo ===================================================
echo.
echo 1. Clearing local temporary build directory...
rmdir /s /q "C:\ggomclick_temp_build" 2>nul
mkdir "C:\ggomclick_temp_build" 2>nul

echo 2. Copying workspace assets to local temp drive...
xcopy /y /q "main.py" "C:\ggomclick_temp_build\" >nul
xcopy /y /q "icon.ico" "C:\ggomclick_temp_build\" >nul
xcopy /e /i /y /q "assets" "C:\ggomclick_temp_build\assets" >nul

echo 3. Running PyInstaller compiler on local drive (UPX disabled, cloud-isolated)...
cd /d "C:\ggomclick_temp_build"
set PATH=D:\Cloud\git\sdevbox\ggomclick\.venv\Scripts;%PATH%
pyinstaller main.py --onefile --noconfirm --clean --windowed --icon=icon.ico --add-data "assets;assets" --noupx --name=ggomclick

if %ERRORLEVEL% NEQ 0 (
    echo.
    echo [ERROR] PyInstaller compilation failed!
    pause
    exit /b %ERRORLEVEL%
)

echo.
echo 4. Closing any running instances of ggomclick.exe...
taskkill /F /IM ggomclick.exe 2>nul
timeout /t 1 /nobreak >nul

echo 5. Copying the generated ggomclick.exe back to your workspace...
cd /d "D:\Cloud\git\sdevbox\ggomclick"
mkdir dist 2>nul
copy /y "C:\ggomclick_temp_build\dist\ggomclick.exe" "dist\ggomclick.exe"

echo 6. Cleaning up temporary folders...
rmdir /s /q "C:\ggomclick_temp_build" 2>nul

echo.
echo ===================================================
echo   [SUCCESS] Standalone EXE created successfully!
echo   Location: D:\Cloud\git\sdevbox\ggomclick\dist\ggomclick.exe
echo ===================================================
echo.
rem pause
