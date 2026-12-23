@echo off
docker rm -f ytproxy-test-login >nul 2>&1
docker run --rm -v ytproxy-test-sample:/sample ytproxy-test:local python -c "from pathlib import Path; Path('/sample/uploads.json').unlink(missing_ok=True); print('Sample cleared. Tap Home.')"
pause
