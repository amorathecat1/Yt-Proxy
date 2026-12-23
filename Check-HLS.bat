@echo off
cd /d "%~dp0"
echo Inspecting the 16-minute benchmark in ytproxy-test. No browser will open.
docker exec -i ytproxy-test python3 -u - < "inspect_hls.py"
if errorlevel 1 echo Check that the ytproxy-test container is running and both files are extracted.
pause
