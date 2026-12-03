param([switch]$CheckOnly, [switch]$Menu)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'

switch ([System.Runtime.InteropServices.RuntimeInformation]::OSArchitecture.ToString()) {
    'X64' { $uvArch = 'x86_64'; $stockfishArch = 'x86-64' }
    'Arm64' { $uvArch = 'aarch64'; $stockfishArch = 'arm64' }
    default { throw 'This check supports 64-bit Windows on x64 or ARM64.' }
}

$cache = Join-Path $env:LOCALAPPDATA 'LichessAutoplay'
$uvDir = Join-Path $cache "uv-0.13.12-$uvArch"
$stockfishDir = Join-Path $cache "stockfish-19-$stockfishArch"

function Get-ToolExecutable($Name, $Directory, $Url, $Filter) {
    $exe = Get-ChildItem -LiteralPath $Directory -Filter $Filter -Recurse -File -ErrorAction SilentlyContinue |
        Select-Object -First 1
    if ($exe) { return $exe.FullName }

    Write-Host "Downloading $Name..."
    New-Item -ItemType Directory -Path $Directory -Force | Out-Null
    $archive = Join-Path $Directory 'download.zip'
    Invoke-WebRequest -UseBasicParsing -Uri $Url -OutFile $archive
    Expand-Archive -LiteralPath $archive -DestinationPath $Directory -Force
    Remove-Item -LiteralPath $archive

    $exe = Get-ChildItem -LiteralPath $Directory -Filter $Filter -Recurse -File | Select-Object -First 1
    if (!$exe) { throw "$Name executable is missing from the archive." }
    return $exe.FullName
}

$uv = Get-ToolExecutable 'uv' $uvDir "https://github.com/astral-sh/uv/releases/download/0.13.12/uv-$uvArch-pc-windows-msvc.zip" 'uv.exe'
$stockfish = Get-ToolExecutable 'Stockfish' $stockfishDir "https://github.com/official-stockfish/Stockfish/releases/download/sf_19/stockfish-windows-$stockfishArch-universal.zip" 'stockfish*.exe'
$requirements = Join-Path $PSScriptRoot 'requirements.txt'
$script = Join-Path $PSScriptRoot 'lichess_autoplay.py'

$mode = if ($CheckOnly) { '--check' } elseif ($Menu) { '--menu' } else { '--watch' }
& $uv run --isolated --python 3.12 --python-preference only-managed --with-requirements $requirements -- $script $mode --engine $stockfish
exit $LASTEXITCODE
