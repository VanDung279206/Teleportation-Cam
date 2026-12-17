param([switch]$SkipAppBuild, [string]$Makensis = "")
$ErrorActionPreference = "Stop"
Set-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
$pythonExe = Join-Path (Get-Location) '.venv\Scripts\python.exe'
$version = (& $pythonExe -c 'from animecam import __version__; print(__version__)').Trim()
if ($version -notmatch '^\d+\.\d+\.\d+$') { throw 'Invalid version.' }
$payloadName = "TeleportationCam-v$version"
if (-not $SkipAppBuild) {
    & .\scripts\build.ps1 -Name $payloadName
    if ($LASTEXITCODE -ne 0) { throw 'App build failed.' }
}
$payload = [IO.Path]::GetFullPath((Join-Path (Get-Location) "dist\$payloadName"))
if (-not (Test-Path -LiteralPath (Join-Path $payload "$payloadName.exe"))) { throw 'App payload missing.' }
foreach ($notice in @('LICENSE', 'THIRD_PARTY_NOTICES.md')) {
    $included = Join-Path $payload "_internal\licenses\$notice"
    if ((Get-FileHash -LiteralPath $included).Hash -ne (Get-FileHash -LiteralPath $notice).Hash) {
        throw "Rebuild the app to include the current $notice."
    }
}
if (-not $Makensis) {
    $Makensis = Join-Path (Get-Location) 'artifacts\toolchain\nsis-3.12\makensis.exe'
    if (-not (Test-Path -LiteralPath $Makensis)) {
        & $pythonExe tools\fetch_nsis.py
        if ($LASTEXITCODE -ne 0) { throw 'Compiler download failed.' }
    }
}
$output = Join-Path (Get-Location) "dist\TeleportationCam-Setup-$version.exe"
$sourceSetup = Join-Path (Get-Location) 'artifacts\native\install-virtual-camera.exe'
$sourceDll = Join-Path (Get-Location) 'artifacts\native\virtual_camera_source.dll'
& $Makensis /INPUTCHARSET UTF8 "/DSOURCE_SETUP=$sourceSetup" "/DSOURCE_DLL=$sourceDll" "/DAPP_VERSION=$version" installer\virtual-camera-source.nsi
if ($LASTEXITCODE -ne 0) { throw 'Camera component compilation failed.' }
& $Makensis /INPUTCHARSET UTF8 "/DPAYLOAD=$payload" "/DSOURCE_EXE=$payloadName.exe" "/DOUTPUT=$output" "/DAPP_VERSION=$version" "/DCAMERA_SETUP=$sourceSetup" installer\TeleportationCam.nsi
if ($LASTEXITCODE -ne 0) { throw 'Installer compilation failed.' }
Write-Host "Installer ready: $output"
