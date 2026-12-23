@echo off
choice /m "Disconnect Google locally and erase imported data"
if errorlevel 2 exit /b
docker rm -f ytproxy-test-login ytproxy-test-sync >nul 2>&1
docker run --rm -v ytproxy-test-auth:/auth -v ytproxy-test-sample:/sample -v ytproxy-test-jobs:/jobs ytproxy-test:local python -c "from pathlib import Path; [p.unlink() for d in ['/auth','/sample','/jobs'] for p in Path(d).iterdir() if p.is_file() and p.name!='budget.json']" || goto fail
echo Disconnected. To reconnect, run start.bat then login.bat.
echo To revoke Google's grant too, visit https://myaccount.google.com/connections
pause
exit /b
:fail
echo Cleanup failed. Check Docker Desktop.
pause
