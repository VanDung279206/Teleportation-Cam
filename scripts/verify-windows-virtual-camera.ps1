param([switch]$Registered)
$ErrorActionPreference = 'Stop'
$project = Split-Path -Parent $PSScriptRoot
& "$project\scripts\build-native.ps1"
Push-Location -LiteralPath "$project\artifacts\native"
try {
    & cl.exe /nologo /LD /MT /O2 /EHsc /std:c++17 /DTELEPORT_TEST_TRANSPORT "$project\native\virtual_camera_output.cpp" /link /OUT:virtual_camera_test.dll mfplat.lib mf.lib mfuuid.lib ole32.lib advapi32.lib
    if ($LASTEXITCODE -ne 0) { throw 'Virtual camera transport probe build failed.' }
    & cl.exe /nologo /MT /O2 /EHsc /std:c++17 "$project\tools\verify_windows_virtual_camera.cpp" /link /OUT:verify_windows_virtual_camera.exe mfplat.lib mf.lib mfuuid.lib mfreadwrite.lib ole32.lib
    if ($LASTEXITCODE -ne 0) { throw 'Virtual camera probe build failed.' }
    $probeArgs = @()
    if ($Registered) { $probeArgs += '--registered' }
    & .\verify_windows_virtual_camera.exe @probeArgs
    if ($LASTEXITCODE -ne 0) { throw 'Virtual camera probe failed.' }
} finally { Pop-Location }
