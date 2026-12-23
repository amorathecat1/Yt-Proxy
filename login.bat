@echo off
cd /d "%~dp0"
if not exist "client.json" (
 echo Read README.txt first. Save the Google Desktop OAuth JSON here as client.json.
 pause
 exit /b 1
)
echo Anyone who can reach port 8001 can browse imported data on your LAN.
echo Offline access saves a Google refresh token in a separate local Docker volume.
echo Signout.bat deletes that connection and the imported library.
echo S = subscribed channel names and public uploads.
echo F = also include your public-video likes and public playlists.
echo C = cancel and keep existing data.
choice /c SFC /m "Select the data to share"
if errorlevel 3 exit /b
if errorlevel 2 (set "LIBRARY_MODE=full") else (set "LIBRARY_MODE=subs")
echo Open the address printed by the helper manually on this PC.
docker run -e LIBRARY_MODE --rm --name ytproxy-test-login -p 127.0.0.1:8765:8765 --mount "type=bind,source=%cd%\client.json,target=/client.json,readonly" -v ytproxy-test-auth:/auth ytproxy-test:local python -u login.py
pause
