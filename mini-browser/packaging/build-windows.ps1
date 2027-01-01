$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
python -m PyInstaller --clean --noconfirm packaging/minibrowser.spec
New-Item -ItemType Directory -Force dist\windows | Out-Null
Copy-Item dist\MiniBrowser.exe dist\windows\MiniBrowser.exe -Force
Write-Host 'Created dist\windows\MiniBrowser.exe'
