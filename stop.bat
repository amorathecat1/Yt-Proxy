@echo off
docker stop ytproxy
docker rm ytproxy
echo.
echo Stopped and removed. Run start.bat to turn it back on.
pause
