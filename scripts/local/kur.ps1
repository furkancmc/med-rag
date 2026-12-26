# Yerel kurulum (Windows PowerShell): .\scripts\local\kur.ps1
Set-Location (Join-Path $PSScriptRoot "..\..")
python -m venv .venv
.\.venv\Scripts\python -m pip install -q -e ".[dev,local,vision]"
.\.venv\Scripts\python -m medrag.bundle fetch
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
Write-Host "Kurulum tamam. Baslatmak icin:"
Write-Host '  1) .env dosyasindaki EVREN_API_KEY= satirina anahtarini yaz'
Write-Host '  2) .\.venv\Scripts\python -m medrag.api'
