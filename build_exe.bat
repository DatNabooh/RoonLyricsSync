@echo off
setlocal
cd /d "%~dp0"

rem Interpreteur utilise pour creer l'environnement virtuel (surchargeable : set PYTHON=...)
if not defined PYTHON (
    where py >nul 2>nul && (set "PYTHON=py -3") || (set "PYTHON=python")
)

if not exist ".venv\Scripts\python.exe" (
    echo [1/3] Creation de l'environnement virtuel...
    %PYTHON% -m venv .venv || goto :error
)
set "VPY=.venv\Scripts\python.exe"

echo [2/3] Installation des dependances...
"%VPY%" -m pip install --upgrade pip || goto :error
"%VPY%" -m pip install -r requirements.txt || goto :error

echo [3/3] Compilation de l'executable...
"%VPY%" -m PyInstaller --noconfirm --clean --onedir --windowed ^
    --name RoonLyricsSync ^
    --icon assets\icon.ico ^
    --add-data "assets\icon.ico;assets" ^
    --exclude-module tkinter ^
    main.py || goto :error

echo.
echo Compilation terminee : dist\RoonLyricsSync\RoonLyricsSync.exe
if not defined NO_PAUSE pause
exit /b 0

:error
echo.
echo ECHEC de la compilation.
if not defined NO_PAUSE pause
exit /b 1
