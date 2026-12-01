# Build gis_worker\province_boundaries_ldd.json from a folder of real LDD province packages, or from an asset that is
# already built (-LddAsset) with the remaining GADM outlines replaced by OCHA cod-ab-tha ADM1 (-OchaZip, C12 method).
# Pinned GIS image, --network=none, root filesystem and every input read-only. The only writable mount is a fresh
# output folder; the result is copied to -Out afterwards. No database, cache or GEE.
# NOTE: with -LddAsset/-OchaZip this image (fiona 1.10.1 / GDAL 3.9.2) produces an OCHA asset whose SHA256 differs
# from the one the system pins (f08e0a55...): 11 coordinates in 9 provinces round to the neighbouring 1e-8 degree.
# For a byte-identical asset, run build_ldd_boundaries.py in a venv with the versions named in its docstring
# (Python 3.11.9, shapely 2.2.0 / GEOS 3.14.1, fiona 1.10.1 / GDAL 3.9.1 on Windows) instead of this script.
#   .\run_build_ldd_boundaries.ps1 -Packages <folder> [-Verify] [-OchaZip <zip>]
#   .\run_build_ldd_boundaries.ps1 -LddAsset <province_boundaries_ldd.json> -OchaZip <zip> [-OchaSimplifyM 25]
param(
    [string]$Packages,
    [string]$LddAsset,
    [string]$OchaZip,
    [int]$OchaSimplifyM = 25,
    [string]$Out,
    [switch]$Verify,
    [int]$Decimals = 0
)
$ErrorActionPreference = 'Stop'
if ([bool]$Packages -eq [bool]$LddAsset) { throw 'Give either -Packages or -LddAsset (with -OchaZip).' }
if ($LddAsset -and -not $OchaZip) { throw '-LddAsset needs -OchaZip.' }
$repo = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$image = 'sha256:fca4560d8a0d0198c0eb75fbf6598314cd8ed4a5e8bafa00e1d7298126aa04c9'
if (-not $Out) { $Out = Join-Path $repo 'green-area-backend\gis_worker\province_boundaries_ldd.json' }
$work = Join-Path $repo ('green-area-backend\.venv\ldd-boundaries-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
New-Item -ItemType Directory -Path $work | Out-Null
$run = @('run', '--rm', '--network=none', '--read-only', '--cap-drop=ALL', '--security-opt=no-new-privileges:true', '--user=65534:65534',
    '--memory=6g', '--pids-limit=64', '--tmpfs=/tmp:rw,nosuid,size=256m,mode=1777',
    '--mount', "type=bind,src=$repo\green-area-backend\gis_worker,dst=/app/gis_worker,readonly",
    '--mount', "type=bind,src=$repo\dev\gis_local\build_ldd_boundaries.py,dst=/app/build_ldd_boundaries.py,readonly",
    '--mount', "type=bind,src=$work,dst=/out")
$args_ = @('--out', '/out/province_boundaries_ldd.json', '--report', '/out/report.json')
if ($Packages) {
    $folder = (Get-Item -LiteralPath $Packages).FullName
    $run += @('--mount', "type=bind,src=$folder,dst=/data,readonly")
    $args_ += @('--base', '/app/gis_worker/province_boundaries.json', '--packages', '/data')
} else {
    $asset = (Get-Item -LiteralPath $LddAsset).FullName
    $run += @('--mount', "type=bind,src=$asset,dst=/in/province_boundaries_ldd.json,readonly")
    $args_ += @('--ldd-asset', '/in/province_boundaries_ldd.json')
}
if ($OchaZip) {
    $zip = (Get-Item -LiteralPath $OchaZip).FullName
    $run += @('--mount', "type=bind,src=$zip,dst=/ocha/tha_admin_boundaries.shp.zip,readonly")
    $args_ += @('--ocha-zip', '/ocha/tha_admin_boundaries.shp.zip', '--ocha-simplify-m', "$OchaSimplifyM")
}
if ($Decimals) { $args_ += @('--decimals', "$Decimals") }
if ($Verify) { $args_ += '--verify' }
$run += @('--entrypoint', 'python3', $image, '-I', '-B', '/app/build_ldd_boundaries.py') + $args_
& docker @run
if ($LASTEXITCODE -ne 0 -or -not (Test-Path (Join-Path $work 'province_boundaries_ldd.json'))) {
    throw "Boundary build failed (docker exit code $LASTEXITCODE); nothing was copied. Work folder: $work"
}
Copy-Item -LiteralPath (Join-Path $work 'province_boundaries_ldd.json') -Destination $Out -Force
"Asset: $Out"
"Report: $(Join-Path $work 'report.json')"
