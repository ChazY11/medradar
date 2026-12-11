# Bootstrap the autonomous evolution loop on a fresh Windows machine.
#
# Measured 2026-12-11 on a CPU-only 16 GB Windows box that had **only curl**: no python,
# no git, no gh. Everything here installs into `C:\evo` (portable, no system Python, no
# MSI, nothing added to Program Files) so the machine's existing state is untouched.
#
# Usage (Administrator):
#     powershell -ExecutionPolicy Bypass -File bootstrap.ps1
#
# What it does NOT do: it never writes a credential. Put the DeepSeek key in
# `C:\evo\.deepseek` and the GitHub token in `C:\evo\.ghtoken` yourself — see README.md.

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$root = 'C:\evo'
New-Item -ItemType Directory -Force -Path $root | Out-Null

# --- 1. Portable Python (embeddable) -------------------------------------------------
$py = Join-Path $root 'py'
if (-not (Test-Path (Join-Path $py 'python.exe'))) {
    $zip = Join-Path $root 'py.zip'
    # 3.12.7 is what the running loop was measured on; bump deliberately, not automatically.
    Invoke-WebRequest -Uri 'https://www.python.org/ftp/python/3.12.7/python-3.12.7-embed-amd64.zip' `
        -OutFile $zip -UseBasicParsing
    Expand-Archive -Path $zip -DestinationPath $py -Force
    Remove-Item $zip -Force

    # An embeddable interpreter ships a `._pth` file that **disables** script-directory
    # insertion *and* ignores PYTHONPATH. Without these lines `python tools/...py` cannot
    # import its own sibling modules (measured: `ModuleNotFoundError: No module named 'common'`).
    $pth = Join-Path $py 'python312._pth'
    $lines = Get-Content $pth
    foreach ($add in @('..\repo', '..\repo\tools', '..\repo\tools\governance')) {
        if ($lines -notcontains $add) { $lines += $add }
    }
    if ($lines -notcontains 'import site') { $lines += 'import site' }
    Set-Content -Path $pth -Value $lines -Encoding ascii
    Write-Output 'python: installed'
} else {
    Write-Output 'python: already present'
}

$pyExe = Join-Path $py 'python.exe'

# --- 2. pip + test dependencies ------------------------------------------------------
& $pyExe -c 'import pip' 2>$null
if ($LASTEXITCODE -ne 0) {
    $gp = Join-Path $root 'get-pip.py'
    Invoke-WebRequest -Uri 'https://bootstrap.pypa.io/get-pip.py' -OutFile $gp -UseBasicParsing
    & $pyExe $gp --no-warn-script-location 2>&1 | Select-Object -Last 2
    Remove-Item $gp -Force
}
& $pyExe -m pip install --quiet --disable-pip-version-check pytest httpx

# --- 3. MinGit (portable) ------------------------------------------------------------
$git = Join-Path $root 'git'
if (-not (Test-Path (Join-Path $git 'cmd\git.exe'))) {
    $release = Invoke-RestMethod -Uri 'https://api.github.com/repos/git-for-windows/git/releases/latest' `
        -UseBasicParsing -Headers @{ 'User-Agent' = 'medradar-evo' }
    $asset = $release.assets | Where-Object { $_.name -like 'MinGit-*-64-bit.zip' } | Select-Object -First 1
    if (-not $asset) { throw 'MinGit asset not found in the latest release' }
    $gz = Join-Path $root 'mingit.zip'
    Invoke-WebRequest -Uri $asset.browser_download_url -OutFile $gz -UseBasicParsing
    Expand-Archive -Path $gz -DestinationPath $git -Force
    Remove-Item $gz -Force
    Write-Output ("mingit: " + $asset.name)
} else {
    Write-Output 'mingit: already present'
}

# Tools and the checkout both shell out to `git`; a subprocess does not see a per-session
# PATH, so this has to be machine-level (measured: `git executable not found: [WinError 2]`
# inside check_licence until this was set).
$gitDir = Join-Path $git 'cmd'
$machinePath = [Environment]::GetEnvironmentVariable('Path', 'Machine')
if ($machinePath -notlike "*$gitDir*") {
    [Environment]::SetEnvironmentVariable('Path', ($machinePath.TrimEnd(';') + ';' + $gitDir), 'Machine')
    Write-Output 'PATH: added MinGit'
}
$env:Path = $env:Path + ';' + $gitDir

# --- 4. Askpass for HTTPS git (token stays in a file, never in a URL or .git/config) --
$askpass = Join-Path $root 'askpass.cmd'
Set-Content -Path $askpass -Value "@type $root\.ghtoken" -Encoding ascii

# --- 5. Report -----------------------------------------------------------------------
Write-Output ('python ' + (& $pyExe -V 2>&1))
Write-Output ('git ' + (& (Join-Path $git 'cmd\git.exe') --version 2>&1))
Write-Output ''
Write-Output 'Next: write C:\evo\.deepseek and C:\evo\.ghtoken, clone the repo to C:\evo\repo,'
Write-Output 'then register run_loop.cmd as a scheduled task (see README.md).'
