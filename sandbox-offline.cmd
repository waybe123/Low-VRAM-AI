@echo off
setlocal
ver > C:\Results\guest.txt
set PATH=C:\Windows\System32;C:\Windows
where python.exe >> C:\Results\guest.txt 2>&1
if exist C:\Windows\System32\msvcp140.dll echo msvcp140 present >> C:\Results\guest.txt
mkdir C:\Validation
cd /d C:\Validation
tar -xf C:\Input\portable.zip
if errorlevel 1 exit /b 1
echo Extracted >> C:\Results\guest.txt
start "" /wait C:\Validation\Low-VRAM-AI\Low-VRAM-AI.exe --verify C:\Input\starter.gguf C:\Input\crt.whl
if exist verification.log copy verification.log C:\Results
if exist verification.json copy verification.json C:\Results\cpu.json
mkdir restart
cd restart
start "" /wait C:\Validation\Low-VRAM-AI\Low-VRAM-AI.exe --verify C:\Input\starter.gguf
if exist verification.json copy verification.json C:\Results\restart.json
cd ..
tar -xf C:\Input\test.zip
if errorlevel 1 exit /b 2
C:\Validation\test\Low-VRAM-AI.exe offline starter qwen > C:\Results\gui.log 2>&1
if exist gui.json copy gui.json C:\Results
if not exist C:\Results\gui.json exit /b 3
if not exist C:\Results\cpu.json exit /b 4
if not exist C:\Results\restart.json exit /b 5
echo finished >> C:\Results\guest.txt
