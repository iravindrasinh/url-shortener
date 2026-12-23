@echo off
setlocal
cd /d "%~dp0"
set "PYTHON=.env\Scripts\python.exe"
if not exist "%PYTHON%" set "PYTHON=.venv\Scripts\python.exe"
if not exist "%PYTHON%" (
    echo Set up Python first. See docs\day-02.md.
    exit /b 1
)

rem Only the optional, project-local PostgreSQL cluster needs a manual start.
set "DATA_DIR=%LOCALAPPDATA%\URLShortener\postgres"
if not defined DATABASE_URL if exist "%DATA_DIR%\PG_VERSION" if exist ".env.local" (
    findstr /L /C:"127.0.0.1:55433/url_shortener" ".env.local" >nul
    if not errorlevel 1 (
        call :start_database
        if errorlevel 1 exit /b 1
    )
)
"%PYTHON%" -m alembic current --check-heads
if errorlevel 1 (
    echo Check PostgreSQL and apply pending migrations. See docs\day-02.md.
    exit /b 1
)
"%PYTHON%" -m uvicorn main:app --host 127.0.0.1 --port 8000
exit /b %errorlevel%

:start_database
set /p PG_VERSION=<"%DATA_DIR%\PG_VERSION"
set "PG_CTL=%ProgramFiles%\PostgreSQL\%PG_VERSION%\bin\pg_ctl.exe"
"%PG_CTL%" -D "%DATA_DIR%" status >nul 2>&1
if errorlevel 1 "%PG_CTL%" -D "%DATA_DIR%" -l "%LOCALAPPDATA%\URLShortener\postgres.log" -w start
exit /b %errorlevel%
