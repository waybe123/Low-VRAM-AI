@echo off
setlocal
rem Within an offline Windows Sandbox, map the ZIP and GGUF read-only at C:\Input.
rem Map a separate empty results directory read-write at C:\Results.
ver > C:\Results\status.txt
mkdir C:\Clean
cd /d C:\Clean
tar.exe -xf C:\Input\app.zip 2>> C:\Results\status.txt
if errorlevel 1 exit /b 1
start "" /wait C:\Clean\Low-VRAM-AI\Low-VRAM-AI.exe --capture
copy desktop.png C:\Results\
start "" /wait C:\Clean\Low-VRAM-AI\Low-VRAM-AI.exe --verify C:\Input\starter.gguf
copy verification.* C:\Results\
if not exist verification.json exit /b 1
echo finished >> C:\Results\status.txt
