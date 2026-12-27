Set-Location (Split-Path $PSScriptRoot)
$env:TALLA_PERSONAL='1'
$env:TALLA_LAB='1'
$env:MODEL_MODE='real'
$env:CATALOG_LIVE='manual'
$env:ALLOW_MANUAL_MEDIA='approved'
$env:VTO_PROVIDER='gemini'
.venv\Scripts\python.exe -m uvicorn talla.main:app --app-dir apps/api --host 127.0.0.1 --port 8015 --ws-max-size 524289 --no-access-log
