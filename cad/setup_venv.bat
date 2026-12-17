@echo off
rem Dust Control 3000 -- Python environment for the CAD generators (Windows).
rem
rem   Double-click this file, or from the repository folder:  cad\setup_venv.bat
rem
rem Creates .venv in the repository root with CadQuery (cad\requirements.txt) and jedi, and checks that
rem CadQuery imports.  Run it again at any time: it reuses the existing .venv and updates the packages.
rem To start from scratch, delete the .venv folder first.
rem
rem Untitled 3000 and its OCP CAD Preview plugin use this .venv automatically; if the project has a
rem .untitled\project.json, its "python" setting is pointed at .venv.
rem Without an editor:  .venv\Scripts\python cad\gates.py   or   .venv\Scripts\python cad\build_all.py

setlocal
cd /d "%~dp0.."
set "VPY=%CD%\.venv\Scripts\python.exe"
set "CHECK=import sys; sys.exit(0 if (3, 11) <= sys.version_info[:2] <= (3, 14) else 1)"

if exist "%VPY%" goto have_venv

rem ---- pick Python 3.11-3.14: the py launcher first, then python on PATH
set "PY="
for %%V in (3.13 3.12 3.14 3.11) do (
    if not defined PY (
        py -%%V -c "%CHECK%" >nul 2>&1 && set "PY=py -%%V"
    )
)
if not defined PY (
    python -c "%CHECK%" >nul 2>&1 && set "PY=python"
)
if not defined PY (
    echo ERROR: no Python 3.11-3.14 found.
    echo        Install one from https://www.python.org/downloads/ ^(tick "Add python.exe to PATH"^)
    echo        or from the Microsoft Store, then run this script again.
    goto fail
)
echo Creating .venv with:
%PY% -V
%PY% -m venv .venv
if errorlevel 1 (
    echo ERROR: could not create the venv.
    goto fail
)
goto install

:have_venv
"%VPY%" -c "%CHECK%" >nul 2>&1
if errorlevel 1 (
    echo ERROR: the existing .venv uses a Python that CadQuery does not support ^(it needs 3.11-3.14^).
    echo        Delete the .venv folder and run this script again.
    goto fail
)
echo Reusing .venv:
"%VPY%" -V

:install
echo Installing CadQuery ^(the first time this downloads a few hundred MB^)...
"%VPY%" -m pip install --quiet --upgrade pip
if errorlevel 1 goto fail
"%VPY%" -m pip install --upgrade -r cad\requirements.txt jedi
if errorlevel 1 goto fail

echo Checking...
"%VPY%" -c "import cadquery; print('CadQuery', cadquery.__version__, 'is ready.')"
if errorlevel 1 (
    echo ERROR: CadQuery does not import ^(see above^).
    goto fail
)

"%VPY%" cad\set_untitled_python.py

echo.
echo Done.  Python for the CAD scripts: %VPY%
echo   .venv\Scripts\python cad\gates.py         sizes + self-test
echo   .venv\Scripts\python cad\build_all.py     every print file into stl\
echo In Untitled 3000: open a script in cad\ and run "CAD: Show 3D Preview".
echo.
pause
exit /b 0

:fail
echo.
pause
exit /b 1
