@echo off
cd /d "%~dp0"
echo Rebuilding with the newest yt-dlp (use this when videos stop working)...
docker stop ytproxy >nul 2>&1
docker rm ytproxy >nul 2>&1
docker build --no-cache -t ytproxy .
if errorlevel 1 goto fail
docker run -d --name ytproxy --restart unless-stopped -p 8000:8000 ytproxy
if errorlevel 1 goto fail
echo.
echo ===== Updated and running! =====
pause
exit /b
:fail
echo.
echo Something went wrong. Is Docker Desktop open and running?
pause
