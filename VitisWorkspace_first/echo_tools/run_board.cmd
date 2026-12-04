@echo off
powershell.exe -NoProfile -Command "if (-not (Get-Process hw_server -ErrorAction SilentlyContinue)) { Start-Process -FilePath 'D:\Xilinx\Vitis\2023.1\bin\hw_server.bat' -ArgumentList '-s','tcp::3121' -WindowStyle Hidden; Start-Sleep -Seconds 2 }"
if errorlevel 1 exit /b %errorlevel%
call "D:\Xilinx\Vitis\2023.1\bin\xsct.bat" "%~dp0run_board.tcl"
exit /b %errorlevel%
