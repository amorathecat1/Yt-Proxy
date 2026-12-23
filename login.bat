@echo off
cd /d "%~dp0"
if not exist "client.json" (
 echo Read README.txt first. Save the Google Desktop OAuth JSON here as client.json.
 pause
 exit /b 1
)
echo The test will publish up to eight public video titles and channel names
echo from your subscriptions to anyone able to reach port 8001 on your network.
echo No passwords or Google tokens will be saved by the helper.
choice /m "Continue on your trusted home network"
if errorlevel 2 exit /b
start "" /b powershell.exe -NoProfile -Command "Start-Sleep -Seconds 3; Start-Process 'http://127.0.0.1:8765/start'"
docker run --rm --name ytproxy-test-login -p 127.0.0.1:8765:8765 --mount "type=bind,source=%cd%\client.json,target=/client.json,readonly" -v ytproxy-test-sample:/sample ytproxy-test:local python -u login.py
pause
