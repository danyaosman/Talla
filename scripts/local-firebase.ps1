$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot)
$java = '.tools\jdk25\bin'
if (Test-Path "$java\java.exe") { $env:Path = "$(Resolve-Path $java);$env:Path" }
$state = '.firebase/local'
$restore = @()
if (Test-Path "$state/firebase-export-metadata.json") { $restore = @("--import=$state") }
& .\apps\web\node_modules\.bin\firebase.cmd emulators:start --only "auth,firestore" --project demo-talla --config apps/web/firebase.json "--export-on-exit=$state" @restore
