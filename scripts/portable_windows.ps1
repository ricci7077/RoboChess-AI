[CmdletBinding()]
param(
    [string]$AssetCache,
    [switch]$Offline
)

$ErrorActionPreference = 'Stop'
$project = Split-Path -Parent $PSScriptRoot
if ($env:PROCESSOR_ARCHITECTURE -ne 'AMD64' -and $env:PROCESSOR_ARCHITEW6432 -ne 'AMD64') {
    throw 'Questa distribuzione richiede Windows x64.'
}
if (-not (Test-Path -LiteralPath (Join-Path $project 'distribuzione.json') -PathType Leaf)) {
    throw 'Estrai prima tutti i file dello ZIP Windows di RoboChess nella stessa cartella.'
}
$lock = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'portable_windows.lock.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$data = Join-Path $project '.local'
$downloads = Join-Path $data 'install-cache'
New-Item -ItemType Directory -Force -Path $downloads | Out-Null
if ($AssetCache) { $AssetCache = (Resolve-Path -LiteralPath $AssetCache).Path }

function Test-Asset($path, $asset) {
    return ((Test-Path -LiteralPath $path -PathType Leaf) -and
            (Get-Item -LiteralPath $path).Length -eq $asset.size -and
            (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -eq $asset.sha256)
}

$setupLock = [IO.File]::Open((Join-Path $data 'install.lock'), 'OpenOrCreate', 'ReadWrite', 'None')
try {
    $runtime = $lock.runtime
    $python = Join-Path $data 'python\python.exe'
    $runtimeStamp = Join-Path $data 'python-release.sha256'
    $installed = Test-Path -LiteralPath $python -PathType Leaf
    if ($installed -and (Test-Path -LiteralPath $runtimeStamp -PathType Leaf)) {
        $installed = (Get-Content -LiteralPath $runtimeStamp -Raw).Trim() -eq $runtime.sha256
    } else {
        $installed = $false
    }
    if (-not $installed) {
        $archive = Join-Path $downloads $runtime.file
        if (-not (Test-Asset $archive $runtime) -and $AssetCache) {
            $cached = Join-Path $AssetCache $runtime.file
            if (Test-Asset $cached $runtime) { $archive = $cached }
        }
        if (-not (Test-Asset $archive $runtime)) {
            if ($Offline) { throw "Archivio verificato non disponibile: $($runtime.file)" }
            Write-Host 'Scarico il runtime Python locale...'
            $partial = "$archive.part"
            try {
                & (Join-Path $env:SystemRoot 'System32\curl.exe') -fsSL --retry 2 --connect-timeout 15 --max-time 300 --proto '=https' --proto-redir '=https' --output $partial $runtime.url
                if ($LASTEXITCODE -ne 0 -or -not (Test-Asset $partial $runtime)) {
                    throw 'Download o verifica SHA-256 del runtime Python falliti.'
                }
                [IO.File]::Copy($partial, $archive, $true)
            } finally {
                if (Test-Path -LiteralPath $partial -PathType Leaf) { Remove-Item -LiteralPath $partial }
            }
        }
        & (Join-Path $env:SystemRoot 'System32\tar.exe') -xzf $archive -C $data
        if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $python -PathType Leaf)) {
            throw 'Estrazione del runtime Python non riuscita.'
        }
        Set-Content -LiteralPath $runtimeStamp -Value $runtime.sha256 -Encoding ASCII
    }
    $setup = @('-I', '-B', (Join-Path $PSScriptRoot 'portable_windows.py'))
    if ($AssetCache) { $setup += @('--asset-cache', $AssetCache) }
    if ($Offline) { $setup += '--offline' }
    & $python @setup
    if ($LASTEXITCODE -ne 0) { throw 'Preparazione locale di RoboChess non riuscita. Puoi riprovare.' }
} finally {
    $setupLock.Dispose()
}
