@echo off
REM Laysco2009 Investment Club - Windows Startup Script
REM ===================================================

echo 🚀 Starting Laysco2009 Investment Club System...
echo.

REM Check if virtual environment exists and activate it
if exist venv\Scripts\activate.bat (
    echo 📦 Activating virtual environment...
    call venv\Scripts\activate.bat
) else (
    echo ⚠️  Virtual environment not found. Using system Python.
)

REM Set environment variables for online access
set FLASK_HOST=0.0.0.0
set FLASK_PORT=5000
set FLASK_DEBUG=False

echo 📍 Configuration:
echo    Host: %FLASK_HOST%
echo    Port: %FLASK_PORT%
echo    Debug: %FLASK_DEBUG%
echo.

echo 🌐 Access URLs:
echo    Local: http://localhost:%FLASK_PORT%
echo    Network: http://YOUR_LOCAL_IP:%FLASK_PORT%
echo    Public: http://YOUR_PUBLIC_IP:%FLASK_PORT% (requires port forwarding)
echo.

echo ⚠️  Press Ctrl+C to stop the server
echo.

REM Start the application
python app.py

echo.
echo 🛑 Server stopped.
pause