@echo off
cd /d "%~dp0"
echo Stopping any old copy...
docker stop ytproxy >nul 2>&1
docker rm ytproxy >nul 2>&1
echo Building (the first time takes a few minutes)...
docker build -t ytproxy .
if errorlevel 1 goto fail
docker run -d --name ytproxy --restart unless-stopped -p 8000:8000 ytproxy
if errorlevel 1 goto fail
echo.
echo ===== DONE! It is running. =====
echo Your computer's address is one of the IPv4 lines below
echo (use the one that looks like 192.168.x.x or 10.0.x.x).
echo On your iPad/phone open:  http://THAT-ADDRESS:8000
echo.
ipconfig | findstr /i "IPv4"
echo.
pause
exit /b
:fail
echo.
echo Something went wrong. Is Docker Desktop open and running?
echo Read the error above, then see the Troubleshooting part of README.txt
pause
