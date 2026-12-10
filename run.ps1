# Starts Frmt Cnvrtr from the source code (for trying out changes).
# First run creates a private Python environment in .venv and installs what's needed.
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    Write-Host "First run: setting up (this takes a minute)..."
    py -3.13 -m venv .venv
    .\.venv\Scripts\python.exe -m pip install --upgrade pip
    .\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
}

$env:PYTHONPATH = "$PSScriptRoot\src"
.\.venv\Scripts\python.exe -m frmt_cnvrtr @args
