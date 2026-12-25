# seanc-has installer for Windows.
#   irm https://raw.githubusercontent.com/saieeshward/Dissertation/main/install.ps1 | iex
$ErrorActionPreference = "Stop"
$Repo = "saieeshward/Dissertation"
$Api  = "https://api.github.com/repos/$Repo/releases/latest"

Write-Host "==> Looking up the latest seanc-has release..." -ForegroundColor Cyan
$release = Invoke-RestMethod -Uri $Api -Headers @{ "Accept" = "application/vnd.github+json" }

$asset = $release.assets | Where-Object { $_.name -like "*windows-x64-setup.exe" } | Select-Object -First 1
if (-not $asset) { Write-Error "No Windows installer found in the latest release."; exit 1 }

Write-Host "==> Latest version: $($release.tag_name)"
Write-Host "==> Downloading $($asset.name)..."
$dest = Join-Path $env:TEMP $asset.name
Invoke-WebRequest -Uri $asset.browser_download_url -OutFile $dest

$sums = $release.assets | Where-Object { $_.name -eq "SHA256SUMS.txt" } | Select-Object -First 1
if ($sums) {
    $sumsPath = Join-Path $env:TEMP "SHA256SUMS.txt"
    Invoke-WebRequest -Uri $sums.browser_download_url -OutFile $sumsPath
    $line = Get-Content $sumsPath | Where-Object { $_ -match [regex]::Escape($asset.name) }
    if ($line) {
        $expected = ($line -split '\s+')[0]
        $actual = (Get-FileHash -Path $dest -Algorithm SHA256).Hash.ToLower()
        if ($expected -ne $actual) { Write-Error "Checksum mismatch! Aborting."; exit 1 }
        Write-Host "==> Checksum verified."
    }
}

Write-Host "==> Launching the installer (no admin rights required)..."
Start-Process -FilePath $dest -Wait
Write-Host "==> Done."
