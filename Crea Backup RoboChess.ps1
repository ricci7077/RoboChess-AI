[CmdletBinding()]
param([Parameter(Mandatory)][string]$Destinazione, [string]$Python, [string]$ArchivioMigrazione,
      [string]$BackupPrecedente)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'scripts/development_python.ps1')
$destination = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Destinazione)
if ([IO.Path]::GetExtension($destination) -ine '.zip') { throw 'La destinazione deve terminare in .zip.' }
$arguments = @('backup', $destination)
if ($ArchivioMigrazione) { $arguments += @('--legacy', (Resolve-Path -LiteralPath $ArchivioMigrazione).Path) }
if ($BackupPrecedente) { $arguments += @('--previous', (Resolve-Path -LiteralPath $BackupPrecedente).Path) }
Invoke-RoboDevelopment -Root $PSScriptRoot -Python $Python -Arguments $arguments
