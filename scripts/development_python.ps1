function Invoke-RoboDevelopment {
    param([string]$Root, [string]$Python, [string[]]$Arguments, [switch]$Bootstrap,
          [switch]$Offline, [string]$AssetCache)

    $ErrorActionPreference = 'Stop'
    if ($Python) { $Python = (Resolve-Path -LiteralPath $Python).Path }
    if (-not $Python) {
        $candidates = @(
            (Join-Path $Root '.venv/Scripts/python.exe'),
            (Join-Path $Root '.local/portability-python/python.exe'),
            (Join-Path $Root '.local/runtimes/cpython-3.13.18-windows-x86_64-none/python.exe')
        )
        foreach ($candidate in $candidates) {
            if (Test-Path -LiteralPath $candidate -PathType Leaf) {
                $Python = $candidate
                break
            }
        }
    }
    if (-not $Python) {
        $py = Get-Command py.exe -ErrorAction SilentlyContinue
        if ($py) {
            $candidate = & $py.Source -3.13 -c 'import sys; print(sys.executable)' 2>$null
            if ($LASTEXITCODE -eq 0 -and $candidate) {
                $version = & $candidate --version
                if (-not $Bootstrap -or $version -eq 'Python 3.13.18') { $Python = $candidate }
            }
        }
    }
    if (-not $Python -and $Bootstrap) {
        $lock = Get-Content -LiteralPath (Join-Path $Root 'scripts/portable_windows.lock.json') -Raw -Encoding UTF8 |
            ConvertFrom-Json
        $asset = $lock.runtime
        $data = Join-Path $Root '.local'
        if ((Test-Path -LiteralPath $data) -and ((Get-Item -LiteralPath $data -Force).Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            throw 'Scegli un checkout con .local nella directory di progetto.'
        }
        $cache = Join-Path $data 'portability-downloads'
        New-Item -ItemType Directory -Force -Path $cache | Out-Null
        if ((Get-Item -LiteralPath $cache -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) {
            throw 'La cache del progetto deve essere una directory locale.'
        }
        $archives = @((Join-Path $cache $asset.file))
        if ($AssetCache) { $archives += (Join-Path $AssetCache $asset.file) }
        $archive = $null
        foreach ($candidate in $archives) {
            if ((Test-Path -LiteralPath $candidate -PathType Leaf) -and
                (Get-Item -LiteralPath $candidate).Length -eq $asset.size -and
                (Get-FileHash -LiteralPath $candidate -Algorithm SHA256).Hash -ieq $asset.sha256) {
                $archive = $candidate
                break
            }
        }
        if (-not $archive) {
            if ($Offline) { throw 'Runtime Python verificato assente dalla cache offline.' }
            $partial = Join-Path $cache ([guid]::NewGuid().ToString() + '.part')
            try {
                & (Join-Path $env:SystemRoot 'System32/curl.exe') -fsSL --retry 2 --connect-timeout 15 --max-time 300 --proto '=https' --proto-redir '=https' -o $partial $asset.url
                if ($LASTEXITCODE -ne 0 -or (Get-Item -LiteralPath $partial).Length -ne $asset.size -or
                    (Get-FileHash -LiteralPath $partial -Algorithm SHA256).Hash -ine $asset.sha256) {
                    throw 'Download o SHA256 del runtime Python inatteso.'
                }
                $archive = $archives[0]
                [IO.File]::Move($partial, $archive)
            } finally {
                if (Test-Path -LiteralPath $partial -PathType Leaf) { Remove-Item -LiteralPath $partial }
            }
        }
        $runtime = Join-Path $data 'portability-python'
        if (Test-Path -LiteralPath $runtime) { throw 'La destinazione del runtime esiste gia.' }
        New-Item -ItemType Directory -Path $runtime | Out-Null
        & (Join-Path $env:SystemRoot 'System32/tar.exe') -xzf $archive --strip-components 1 -C $runtime
        if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath (Join-Path $runtime 'python.exe') -PathType Leaf)) {
            throw 'Estrazione del runtime Python non riuscita.'
        }
        $Python = Join-Path $runtime 'python.exe'
    }
    if (-not $Python) { throw 'Indica -Python oppure esegui prima Ripristina RoboChess.ps1.' }
    Push-Location -LiteralPath $Root
    try {
        & $Python -B -m scripts.development_portability @Arguments
        if ($LASTEXITCODE -ne 0) { throw "Operazione RoboChess terminata con codice $LASTEXITCODE." }
    } finally { Pop-Location }
}
