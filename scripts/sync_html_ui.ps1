param(
    [string]$SourcePath
)

$ErrorActionPreference = "Stop"

$destinationRoot = (Resolve-Path -Path (Join-Path $PSScriptRoot "..")).Path
$uiStaticPath = Join-Path $destinationRoot "ui_static"

if ([string]::IsNullOrWhiteSpace($SourcePath)) {
    $SourcePath = Join-Path $destinationRoot "..\UI_USING_HTML"
}

if (-not (Test-Path -LiteralPath $SourcePath)) {
    throw "Could not find the UI source folder at '$SourcePath'. Pass -SourcePath with the correct UI_USING_HTML path."
}

$sourceRoot = (Resolve-Path -LiteralPath $SourcePath).Path

$runtimeEntries = @(
    "index.html",
    "meetings.html",
    "chat.html",
    "admin",
    "teacher",
    "student",
    "assets"
)

New-Item -ItemType Directory -Path $uiStaticPath -Force | Out-Null

foreach ($entry in $runtimeEntries) {
    $sourceItem = Join-Path $sourceRoot $entry
    $destinationItem = Join-Path $uiStaticPath $entry
    if (-not (Test-Path -LiteralPath $sourceItem)) {
        continue
    }

    if ((Get-Item -LiteralPath $sourceItem).PSIsContainer) {
        New-Item -ItemType Directory -Path $destinationItem -Force | Out-Null
        $null = robocopy $sourceItem $destinationItem /MIR /R:1 /W:1 /NFL /NDL /NJH /NJS /NC /NS /NP
        if ($LASTEXITCODE -ge 8) {
            throw "robocopy failed while syncing $entry with exit code $LASTEXITCODE"
        }
    } else {
        Copy-Item -LiteralPath $sourceItem -Destination $destinationItem -Force
    }
}

Write-Host "Synced HTML UI to $uiStaticPath"
