# Development-only local verification. Do not redistribute the resulting folder.
$ErrorActionPreference = "Stop"
if ([Environment]::OSVersion.Platform -ne [PlatformID]::Win32NT) {
    throw "Use a Windows development computer."
}
function Invoke-BakTuneTool {
    param([string]$Program, [string[]]$Arguments)
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Program returned $LASTEXITCODE" }
}
$root = Split-Path -Parent $PSScriptRoot
Push-Location $root
try {
    if (git status --porcelain) { throw "Use a clean checkout for source and engine parity." }
    if ($LASTEXITCODE -ne 0) { throw "Cannot inspect checkout." }
    Invoke-BakTuneTool "uv" @("sync", "--locked", "--extra", "mcp")
    $python = Join-Path $root ".venv/Scripts/python.exe"
    Invoke-BakTuneTool $python @("tools/platform_preflight.py", "--smoke")
    Push-Location desktop
    try {
        Invoke-BakTuneTool "npm.cmd" @("ci")
        Invoke-BakTuneTool "npm.cmd" @("run", "build")
        Invoke-BakTuneTool $python @("prepare.py")
        Push-Location src-tauri
        try {
            Invoke-BakTuneTool "cargo" @("test", "--release", "--locked")
            Invoke-BakTuneTool "cargo" @("build", "--release", "--locked")
        } finally { Pop-Location }
    } finally { Pop-Location }
    $preview = Join-Path ([IO.Path]::GetTempPath()) ("BakTune-" + [Guid]::NewGuid().ToString("N"))
    $runtime = Join-Path $preview "runtime"
    New-Item -ItemType Directory -Path $runtime | Out-Null
    $sources = Join-Path $preview "source.zip"
    Invoke-BakTuneTool "git" @("archive", "--format=zip", "--output=$sources", "HEAD", "--",
        ".python-version", "README.md", "pyproject.toml", "uv.lock", "scripts", "assets")
    Expand-Archive -LiteralPath $sources -DestinationPath $runtime
    Push-Location $runtime
    try {
        Invoke-BakTuneTool "uv" @("sync", "--locked", "--no-dev", "--extra", "mcp")
        Invoke-BakTuneTool ".\.venv\Scripts\python.exe" @("-EsB", "-X", "utf8", "-c",
            "import sys; sys.path.insert(0, 'scripts'); import desktop_worker, projects, song_review, strings_export")
    } finally { Pop-Location }
    Copy-Item -LiteralPath "desktop/src-tauri/target/release/baktune-desktop.exe" -Destination (Join-Path $preview "BakTune.exe")
    Write-Output "Local preview created in $preview. Keep it here because the Python environment uses absolute paths."
} finally { Pop-Location }
