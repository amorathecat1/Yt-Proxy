@echo off
cd /d "%~dp0"
docker info >nul 2>&1 || goto fail
docker build -t ytproxy-test:local . || goto fail
docker rm -f ytproxy-test-sync ytproxy-test >nul 2>&1
docker run -d --name ytproxy-test --init --mount type=volume,src=ytproxy-test-sample,dst=/sample,readonly -v ytproxy-test-jobs:/jobs -p 8001:8001 ytproxy-test:local || goto fail
docker run -d --name ytproxy-test-sync --init -v ytproxy-test-auth:/auth -v ytproxy-test-sample:/sample -v ytproxy-test-jobs:/jobs ytproxy-test:local python -u sync.py || goto fail
echo Test started. Your original proxy is unchanged.
echo On the Mini use the same PC address as before, ending in :8001
ipconfig | findstr /i "IPv4"
pause
exit /b
:fail
echo Start failed. Check Docker Desktop and whether port 8001 is free.
pause
exit /b 1
