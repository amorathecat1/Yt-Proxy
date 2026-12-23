@echo off
cd /d "%~dp0"
docker info >nul 2>&1 || goto fail
docker build -t ytproxy-test:local . || goto fail
docker rm -f ytproxy-test >nul 2>&1
docker run -d --name ytproxy-test --init --mount type=volume,src=ytproxy-test-sample,dst=/sample,readonly -p 8001:8001 ytproxy-test:local || goto fail
echo Test started. Your original proxy is unchanged.
echo On the Mini use the same PC address as before, ending in :8001
ipconfig | findstr /i "IPv4"
timeout /t 2 >nul
start "" "http://127.0.0.1:8001/"
pause
exit /b
:fail
echo Start failed. Check Docker Desktop and whether port 8001 is free.
pause
exit /b 1
