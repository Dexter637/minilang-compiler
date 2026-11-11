@echo off
setlocal EnableExtensions
title MiniLang Workbench Launcher

rem ===================================================================
rem  MiniLang local graphical workbench - one click launcher
rem
rem  Usage:
rem    1. double-click this file
rem    2. or run from any directory:
rem         web\start-workbench.bat [options]
rem
rem  Options:
rem    --port N    service port, default 8765
rem    --rebuild   force rebuild of web assets: npm ci + npm run build
rem    --install   force python -m pip install -e .
rem    --check     print the resolved environment and planned commands,
rem                then exit without building, installing or serving
rem
rem  Default steps:
rem    1. locate repo root (this script must stay in <repo>\web)
rem    2. locate a usable Python 3.11+
rem    3. build web assets only if minilang\web_static\index.html is missing
rem    4. run pip install -e . only if "import minilang" fails
rem    5. launch "minilang ui"; if minilang.exe is not on PATH, fall back
rem       to "python -m minilang.cli ui"
rem
rem  The server binds 127.0.0.1 only and minilang opens the browser itself.
rem  Close this window or press Ctrl+C to stop the server.
rem
rem  WARNING - keep this file ASCII-only.
rem  cmd.exe opens a .bat using the console code page that is active at
rem  that moment, and locates later lines by character count. Non-ASCII
rem  bytes saved as UTF-8 therefore shift every following line and the
rem  script self-destructs with errors like "'dex.html' is not
rem  recognized". Do not add Chinese text here; put localized messages in
rem  a separate UTF-8 text file and "type" it after "chcp 65001".
rem ===================================================================

rem Capture the script directory BEFORE any "shift": shift also moves %0,
rem so a later %~dp0 would resolve against the wrong token.
set "SCRIPT_DIR=%~dp0"

set "PORT=8765"
set "REBUILD=0"
set "DO_INSTALL=0"
set "CHECKONLY=0"
set "PY="
set "PYARGS="
set "PYVER="
set "IMPORT_OK=0"
set "RC=0"

rem ----------------------- parse arguments -----------------------
:parse_args
if "%~1"=="" goto after_args
if /i "%~1"=="--port" goto opt_port
if /i "%~1"=="-p" goto opt_port
if /i "%~1"=="--rebuild" goto opt_rebuild
if /i "%~1"=="-r" goto opt_rebuild
if /i "%~1"=="--install" goto opt_install
if /i "%~1"=="--check" goto opt_check
if /i "%~1"=="-c" goto opt_check
echo [warn] unknown option ignored: %~1
shift
goto parse_args

:opt_port
if "%~2"=="" goto err_port
set "PORT=%~2"
shift
shift
goto parse_args

:opt_rebuild
set "REBUILD=1"
shift
goto parse_args

:opt_install
set "DO_INSTALL=1"
shift
goto parse_args

:opt_check
set "CHECKONLY=1"
shift
goto parse_args

rem ----------------------- banner + layout -----------------------
:after_args
echo ===========================================================
echo   MiniLang workbench
echo   port : %PORT%
echo   url  : http://127.0.0.1:%PORT%/
echo ===========================================================
echo.

pushd "%SCRIPT_DIR%.." >nul 2>nul
if errorlevel 1 goto err_layout
set "ROOT=%CD%"
popd >nul 2>nul
set "WEBDIR=%ROOT%\web"
if not exist "%ROOT%\minilang\cli.py" goto err_layout
if not exist "%WEBDIR%\package.json" goto err_layout
echo [1/5] repo root : %ROOT%

rem ----------------------- locate python -----------------------
where python >nul 2>nul
if not errorlevel 1 (
    python -c "import sys" >nul 2>nul
    if not errorlevel 1 set "PY=python"
)
if not defined PY (
    where py >nul 2>nul
    if not errorlevel 1 (
        py -3 -c "import sys" >nul 2>nul
        if not errorlevel 1 (
            set "PY=py"
            set "PYARGS=-3"
        )
    )
)
if not defined PY goto err_python
for /f "delims=" %%V in ('%PY% %PYARGS% -V') do set "PYVER=%%V"
%PY% %PYARGS% -c "import sys;sys.exit(0 if sys.version_info>=(3,11) else 1)" >nul 2>nul
if errorlevel 1 goto err_pyver
echo [2/5] python    : %PY% %PYARGS%  %PYVER%

rem ----------------------- web assets -----------------------
if /i "%REBUILD%"=="1" (
    echo [3/5] assets    : rebuild requested
    goto do_build
)
if exist "%ROOT%\minilang\web_static\index.html" (
    echo [3/5] assets    : already built, skip
    goto after_build
)
echo [3/5] assets    : missing, build required

:do_build
if /i "%CHECKONLY%"=="1" (
    echo        would run: npm ci, only when web\node_modules is missing
    echo        would run: npm run build
    goto after_build
)
where npm >nul 2>nul
if errorlevel 1 goto err_npm
pushd "%WEBDIR%"
if not exist "node_modules" (
    echo        run: npm ci
    call npm ci
    if errorlevel 1 (
        echo [warn] npm ci failed, trying npm install
        call npm install
        if errorlevel 1 goto err_build
    )
)
echo        run: npm run build
call npm run build
if errorlevel 1 goto err_build
popd
if not exist "%ROOT%\minilang\web_static\index.html" goto err_build
echo        assets built

rem ----------------------- python package -----------------------
:after_build
pushd "%ROOT%"
%PY% %PYARGS% -c "import minilang" >nul 2>nul
if not errorlevel 1 set "IMPORT_OK=1"
if /i "%DO_INSTALL%"=="1" goto do_install
if "%IMPORT_OK%"=="1" (
    echo [4/5] package   : importable, skip pip install
    goto launch
)
echo [4/5] package   : not importable, install required

:do_install
if /i "%CHECKONLY%"=="1" (
    echo        would run: python -m pip install -e .
    goto launch
)
echo        run: %PY% %PYARGS% -m pip install -e .  from %CD%
%PY% %PYARGS% -m pip install -e .
if errorlevel 1 goto err_install
echo        installed

rem ----------------------- launch server -----------------------
:launch
where minilang >nul 2>nul
if errorlevel 1 goto launch_module
echo [5/5] launch    : minilang ui --port %PORT%
if /i "%CHECKONLY%"=="1" goto check_done
echo        the browser opens automatically; close this window to stop
echo.
call minilang ui --port %PORT%
set "RC=%ERRORLEVEL%"
goto done

:launch_module
echo [5/5] launch    : python -m minilang.cli ui --port %PORT%
echo        minilang.exe is not on PATH, using the module form instead
if /i "%CHECKONLY%"=="1" goto check_done
echo        the browser opens automatically; close this window to stop
echo.
%PY% %PYARGS% -m minilang.cli ui --port %PORT%
set "RC=%ERRORLEVEL%"
goto done

rem ----------------------- exit paths -----------------------
:check_done
popd >nul 2>nul
echo.
echo [check] environment looks usable, nothing was started
echo.
pause
endlocal
exit /b 0

:done
popd >nul 2>nul
echo.
echo server stopped, exit code %RC%
echo.
pause
endlocal
exit /b %RC%

rem ----------------------- errors -----------------------
:err_port
echo [error] --port needs a number, for example: --port 8765
goto fail_pause

:err_layout
echo [error] MiniLang repo layout not found
echo         keep this script inside ^<repo^>\web and do not copy it out
goto fail_pause

:err_python
echo [error] no usable Python 3 found
echo         install Python 3.11 or newer and make sure python or py is on PATH
goto fail_pause

:err_pyver
echo [error] Python is too old, 3.11 or newer is required
echo         detected: %PYVER%
goto fail_pause

:err_npm
echo [error] npm not found, cannot build the web assets
echo         building needs Node.js 22.12 or newer
echo         if assets already exist, run --check to confirm
goto fail_pause

:err_build
echo [error] npm run build failed, see the npm output above
popd >nul 2>nul
goto fail_pause

:err_install
echo [error] python -m pip install -e . failed, see the output above
goto fail_pause

:fail_pause
echo.
pause
endlocal
exit /b 1