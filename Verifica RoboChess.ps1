[CmdletBinding()]
param([string]$Python, [string]$Backup, [switch]$Smoke)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'scripts/development_python.ps1')
$arguments = @('verify')
if ($Backup) { $arguments += @('--backup', (Resolve-Path -LiteralPath $Backup).Path) }
if ($Smoke) { $arguments += '--smoke' }
Invoke-RoboDevelopment -Root $PSScriptRoot -Python $Python -Arguments $arguments
