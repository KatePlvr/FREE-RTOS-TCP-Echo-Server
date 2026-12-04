@echo off
call "D:\Xilinx\Vitis\2023.1\bin\xsct.bat" "%~dp0build_echo.tcl"
exit /b %errorlevel%
