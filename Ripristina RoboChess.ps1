[CmdletBinding()]
param([string]$Python, [string]$Backup, [string]$AssetCache, [switch]$Offline, [switch]$Cad)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'scripts/development_python.ps1')
$arguments = @('restore')
if ($Backup) { $arguments += @('--backup', (Resolve-Path -LiteralPath $Backup).Path) }
if ($AssetCache) {
    $AssetCache = (Resolve-Path -LiteralPath $AssetCache).Path
    $arguments += @('--asset-cache', $AssetCache)
}
if ($Offline) { $arguments += '--offline' }
if ($Cad) { $arguments += '--cad' }
Invoke-RoboDevelopment -Root $PSScriptRoot -Python $Python -Arguments $arguments -Bootstrap -Offline:$Offline -AssetCache $AssetCache
