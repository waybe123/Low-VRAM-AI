$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$archive='llama-b13171-bin-win-cpu-x64.zip'
Invoke-WebRequest "https://github.com/ggml-org/llama.cpp/releases/download/b13171/$archive" -OutFile $archive
if ((Get-FileHash $archive).Hash -ne '5D91F747A77F5418BA825EC7F6B7A51C31FDBADA720A51AD6BA3C3982525FBEF'){throw 'Unexpected archive'}
Expand-Archive $archive -DestinationPath llama
Invoke-WebRequest https://raw.githubusercontent.com/ggml-org/llama.cpp/b13171/LICENSE -OutFile llama/LICENSE
python -m PyInstaller --windowed --onedir --name Low-VRAM-AI --add-data 'catalog.json;.' --add-data 'media.py;.' --add-data 'temporal.py;.' --add-data 'media-lock.txt;.' desktop.py
if ($LASTEXITCODE){throw 'Build failed'}
Copy-Item llama dist/Low-VRAM-AI -Recurse
