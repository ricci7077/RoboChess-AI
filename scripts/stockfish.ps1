# Installa Stockfish 19 x64 solo nella cartella locale del progetto.
$ErrorActionPreference = "Stop"
$project = Split-Path -Parent $PSScriptRoot
$folder = Join-Path $project ".local\stockfish"
$exe = Join-Path $folder "stockfish\stockfish-windows-x86-64-universal.exe"
if (Test-Path -LiteralPath $exe) {
    Write-Output "Motore già presente: $exe"
    return
}
New-Item -ItemType Directory -Force -Path $folder | Out-Null
$zip = Join-Path $folder "download.zip"
$source = "https://github.com/official-stockfish/Stockfish/releases/download/sf_19/stockfish-windows-x86-64-universal.zip"
Invoke-WebRequest -Uri $source -OutFile $zip
$expected = "3c8bf1f9ea66a09350a40df4f632288285ac206d99f33ab5842c408fc30b48a7"
if ((Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash -ne $expected) {
    throw "Verifica SHA-256 di Stockfish fallita."
}
Expand-Archive -LiteralPath $zip -DestinationPath $folder
if (-not (Test-Path -LiteralPath $exe)) { throw "Eseguibile Stockfish assente dopo l'estrazione." }
Write-Output $exe
