@echo off
setlocal EnableExtensions
title Flow Manager -- Build

set "FLOW_MANAGER_VERSION=%~1"
if "%FLOW_MANAGER_VERSION%"=="" set "FLOW_MANAGER_VERSION=0.0.0"

echo.
echo  ============================================
echo   FLOW MANAGER  --  Egyfajlos build
echo   HGL Group Hungary - Ecommerce Flow
echo  ============================================
echo.

:: Python ellenorzés
echo  [ELLENORZES] Python verzio...
python --version
if errorlevel 1 (
    echo  [HIBA] Python nem talalhato. Telepitsd a Python 3.10+ verziot.
    pause
    exit /b 1
)
echo.

:: Sajat kornyezet: a kozos gepi Python csomagjai nem kerulhetnek az EXE-be.
echo  [1/3] Build-kornyezet (.build-venv), rogzitett csomagok...
set "PYTHONNOUSERSITE=1"
if not exist ".build-venv\Scripts\python.exe" python -m venv .build-venv
if errorlevel 1 (
    echo  [HIBA] A build-kornyezet nem hozhato letre.
    pause
    exit /b 1
)
set "PATH=%~dp0.build-venv\Scripts;%PATH%"
python -m pip install --require-hashes -r requirements-build.txt --quiet --disable-pip-version-check
if errorlevel 1 (
    echo  [HIBA] Csomag telepites sikertelen. Ellenorizd a net kapcsolatot.
    pause
    exit /b 1
)
echo  [OK]  Csomagok rendben.
echo.

:: A CSS es a betukeszlet a repoban levo, atnezett valtozat; a build nem tolt le semmit.
:: Frissitesuk kezzel: python prepare_assets.py, utana commit.
echo  [2/3] Vendor assets ellenorzese...
git diff --quiet HEAD -- assets/vendor assets/fonts
if errorlevel 1 (
    echo  [HIBA] Az assets\vendor vagy assets\fonts elter a commitolt valtozattol.
    pause
    exit /b 1
)
for %%F in (assets\vendor\bootstrap-cyborg.min.css assets\vendor\inter-font.css assets\fonts\inter_00.woff2) do if not exist "%%F" (
    echo  [HIBA] Hianyzo fajl: %%F
    pause
    exit /b 1
)
echo  [OK]  Vendor assets rendben.
echo.

:: Build
echo  [3/3] Build inditasa...
echo        Regi dist/build mappak torlese...
if exist dist  rmdir /s /q dist
if exist build rmdir /s /q build
python scripts\write_build_version.py --version "%FLOW_MANAGER_VERSION%" --output "flow_manager_version.txt"
if errorlevel 1 (
    echo  [HIBA] A build verzio fajl letrehozasa sikertelen.
    exit /b 1
)
echo        PyInstaller futtatasa (ez 2-5 percet vehet igenybe)...
echo.

set "FLOW_MANAGER_VERSION=%FLOW_MANAGER_VERSION%"
:: A FlowManager.spec EXE konfiguracioja PyInstaller --onefile modot hasznal.
python -m PyInstaller --clean --noconfirm FlowManager.spec
set "PYINSTALLER_EXIT=%ERRORLEVEL%"
if exist flow_manager_version.txt del /q flow_manager_version.txt

if not "%PYINSTALLER_EXIT%"=="0" (
    echo.
    echo  [HIBA] PyInstaller build sikertelen. Nezd meg a fenti hibauzeneteket.
    pause
    exit /b 1
)

:: Kesz
echo.
echo  ============================================
echo   BUILD KESZ!
echo  ============================================
echo.
if not exist release mkdir release
if exist release\FlowManager.exe del /q release\FlowManager.exe
if exist release\manifest.json del /q release\manifest.json
if exist release\FlowManager.exe.sig del /q release\FlowManager.exe.sig
copy /y "dist\FlowManager.exe" "release\FlowManager.exe" >nul
python scripts\create_release_manifest.py --exe "release\FlowManager.exe" --version "%FLOW_MANAGER_VERSION%" --output "release\manifest.json"
if errorlevel 1 (
    echo  [HIBA] Manifest keszitese sikertelen.
    exit /b 1
)
copy /y "docs\RELEASE_NOTES.md" "release\RELEASE_NOTES.md" >nul
copy /y "docs\UPDATER.md" "release\UPDATER.md" >nul
python scripts\verify_release.py release
if errorlevel 1 (
    echo  [HIBA] A kiadasi mappa ellenorzese sikertelen.
    exit /b 1
)
echo  Eredmeny:   release\
echo.
echo  Telepites:
echo    1. A release\FlowManager.exe fajlt tetszoleges irhato helyrol inditsd.
echo    2. A kozosen hasznalt Excel/OneDrive munkater marad a jelenlegi helyen.
echo    3. Frissiteskor az EXE melle kerul ideiglenesen a hash-elt letoltes.
echo.
pause
