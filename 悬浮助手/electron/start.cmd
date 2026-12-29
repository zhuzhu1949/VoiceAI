@echo off
set "ELECTRON_RUN_AS_NODE="
powershell -NoProfile -WindowStyle Hidden -Command "Start-Process -FilePath '%~dp0node_modules\electron\dist\electron.exe' -ArgumentList '%~dp0' -WorkingDirectory '%~dp0'"
exit /b 0
