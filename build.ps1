<#
  Builds Frmt Cnvrtr with one command:

      powershell -ExecutionPolicy Bypass -File .\build.ps1

  Produces, in the "dist" folder:
    - FrmtCnvrtr-<version>-setup.exe     the installer
    - FrmtCnvrtr-<version>-portable.zip  the app as a folder, no installation needed
    - FrmtCnvrtr\                        the same app folder, unzipped
    - SHA256SUMS.txt                     checksums people can use to verify the downloads

  Options:  -SkipTests       don't run the automated tests first
            -SkipInstaller   only build the app folder and the zip
#>
param([switch]$SkipTests, [switch]$SkipInstaller)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

function Step([string]$Message) { Write-Host "`n==> $Message" -ForegroundColor Cyan }
function Check([string]$What) { if ($LASTEXITCODE -ne 0) { throw "$What failed (exit code $LASTEXITCODE)." } }

$py = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) {
    Step "Creating a private Python environment (.venv)"
    if (Get-Command py -ErrorAction SilentlyContinue) { py -3.13 -m venv .venv }
    if (-not (Test-Path $py)) { python -m venv .venv }  # e.g. on GitHub's build machines
    if (-not (Test-Path $py)) { throw "Couldn't create the Python environment. Is Python 3.13 installed?" }
}

Step "Installing the libraries the app needs"
& $py -m pip install --disable-pip-version-check --quiet -r requirements-dev.txt -r requirements-build.txt
Check "Installing libraries"

if (-not $SkipTests) {
    Step "Running the automated tests"
    & $py -m pytest -q -p no:cacheprovider; Check "The tests"
}

$version = (& $py -c "import sys; sys.path.insert(0, 'src'); import frmt_cnvrtr; print(frmt_cnvrtr.__version__)").Trim()
Step "Packaging Frmt Cnvrtr $version"
Remove-Item -Recurse -Force dist, build -ErrorAction SilentlyContinue
& $py packaging\prepare_build.py; Check "Preparing build files"
& $py -m PyInstaller packaging\FrmtCnvrtr.spec --noconfirm --clean --log-level WARN --distpath dist --workpath build\pyinstaller
Check "PyInstaller"
& $py packaging\collect_licenses.py dist\FrmtCnvrtr; Check "Collecting licenses"

Step "Checking that the packaged app really converts files"
& $py packaging\smoke_test.py dist\FrmtCnvrtr\FrmtCnvrtr.exe build\smoke; Check "The smoke test"

Step "Making the portable zip"
$zip = "dist\FrmtCnvrtr-$version-portable.zip"
Compress-Archive -Path dist\FrmtCnvrtr -DestinationPath $zip -CompressionLevel Optimal -Force

if (-not $SkipInstaller) {
    Step "Making the installer"
    $iscc = (Get-Command ISCC.exe -ErrorAction SilentlyContinue).Source
    if (-not $iscc) {
        $iscc = @("$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe",
                  "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
                  "$env:ProgramFiles\Inno Setup 6\ISCC.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
    }
    if (-not $iscc) { throw "Inno Setup 6 is not installed. Install it with:  winget install JRSoftware.InnoSetup --scope user" }
    & $iscc /Q "/DAppVersion=$version" packaging\installer.iss; Check "Inno Setup"
}

Step "Writing checksums (SHA256SUMS.txt)"
Get-ChildItem dist -File | Where-Object { $_.Extension -in ".exe", ".zip" } | ForEach-Object {
    "{0}  {1}" -f (Get-FileHash $_.FullName -Algorithm SHA256).Hash.ToLower(), $_.Name
} | Set-Content -Encoding ascii dist\SHA256SUMS.txt

Step "Done"
Get-ChildItem dist -File | ForEach-Object { "{0,-40} {1,8:N1} MB" -f $_.Name, ($_.Length / 1MB) }
