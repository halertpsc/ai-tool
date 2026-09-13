<#
.SYNOPSIS
    Bootstrap installer for vllm-cli (Windows).

.DESCRIPTION
    Downloads (via git clone/pull) and installs vllm-cli into an isolated
    virtual environment, then exposes the `vllm-cli` command on PATH.

.EXAMPLE
    iwr https://raw.githubusercontent.com/halertpsc/ai-tool/main/install.ps1 | iex

.EXAMPLE
    # Safer alternative: download, inspect, then run.
    iwr -useb -o install.ps1 https://raw.githubusercontent.com/halertpsc/ai-tool/main/install.ps1
    powershell -ExecutionPolicy Bypass -File install.ps1
#>

$ErrorActionPreference = 'Stop'

$RepoUrl    = 'https://github.com/halertpsc/ai-tool.git'
$InstallDir = if ($env:VLLM_CLI_INSTALL_DIR) { $env:VLLM_CLI_INSTALL_DIR } else { Join-Path $env:LOCALAPPDATA 'vllm-cli' }
$SrcDir     = Join-Path $InstallDir 'src'
$VenvDir    = Join-Path $InstallDir 'venv'
$BinDir     = Join-Path $env:LOCALAPPDATA 'vllm-cli\bin'
$Launcher   = Join-Path $BinDir 'vllm-cli.cmd'
$MinPyMajor = 3
$MinPyMinor = 9

function Write-Log([string]$Message) {
    Write-Host "[install] $Message" -ForegroundColor Cyan
}

function Write-Warn([string]$Message) {
    Write-Host "[install] warning: $Message" -ForegroundColor Yellow
}

function Fail([string]$Step, [string]$Message) {
    Write-Host "[install] failed at: $Step" -ForegroundColor Red
    Write-Host $Message -ForegroundColor Red
    exit 1
}

# Native executables (git.exe, pip.exe, python.exe) don't throw on failure in
# PowerShell 5.1 -- a non-zero exit code just sets $LASTEXITCODE. try/catch
# alone won't catch that, so every native call that must not silently
# continue on failure goes through this helper.
function Invoke-Checked {
    param(
        [Parameter(Mandatory)][string]$Step,
        [Parameter(Mandatory)][string]$FailMessage,
        [Parameter(Mandatory)][scriptblock]$Action
    )
    $global:LASTEXITCODE = 0
    try {
        & $Action
    } catch {
        Fail $Step "$FailMessage`n$_"
    }
    if ($LASTEXITCODE -ne 0) {
        Fail $Step $FailMessage
    }
}

# --- 2.2 / 2.3 package-manager helpers -------------------------------------
function Get-PackageManager {
    if (Get-Command winget -ErrorAction SilentlyContinue) { return 'winget' }
    if (Get-Command choco -ErrorAction SilentlyContinue) { return 'choco' }
    return $null
}

function Install-Package([string]$WingetId, [string]$ChocoId, [string]$PkgManager) {
    switch ($PkgManager) {
        'winget' { winget install --id $WingetId -e --accept-source-agreements --accept-package-agreements }
        'choco'  { choco install $ChocoId -y }
    }
}

# --- 2.2 Ensure git ----------------------------------------------------------
function Ensure-Git {
    if (Get-Command git -ErrorAction SilentlyContinue) { return }
    Write-Log "git not found."
    $pkgManager = Get-PackageManager
    if (-not $pkgManager) {
        Fail 'git prerequisite' "git is required but was not found, and neither winget nor choco is available. Install git manually (see https://git-scm.com/downloads) and re-run this script."
    }
    Write-Log "Installing git via $pkgManager..."
    try {
        Install-Package -WingetId 'Git.Git' -ChocoId 'git' -PkgManager $pkgManager
    } catch {
        Fail 'git prerequisite' "Failed to install git via $pkgManager. Install git manually (see https://git-scm.com/downloads) and re-run this script."
    }
    if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
        Fail 'git prerequisite' "git installation via $pkgManager completed but 'git' is still not on PATH. Open a new shell and re-run, or install git manually."
    }
}

# --- 2.3 Ensure Python >= 3.9 -------------------------------------------------
$script:PythonBin = $null

function Test-PythonVersion([string]$Exe) {
    try {
        & $Exe -c "import sys; sys.exit(0 if sys.version_info >= ($MinPyMajor, $MinPyMinor) else 1)" 2>$null
        return ($LASTEXITCODE -eq 0)
    } catch {
        return $false
    }
}

function Find-Python {
    if (Get-Command py -ErrorAction SilentlyContinue) {
        try {
            & py -3 -c "import sys" 2>$null
            if ($LASTEXITCODE -eq 0 -and (Test-PythonVersion 'py -3')) {
                $script:PythonBin = 'py'
                $script:PythonArgs = @('-3')
                return $true
            }
        } catch {}
    }
    foreach ($candidate in @('python3', 'python')) {
        $cmd = Get-Command $candidate -ErrorAction SilentlyContinue
        if ($cmd -and (Test-PythonVersion $cmd.Source)) {
            $script:PythonBin = $cmd.Source
            $script:PythonArgs = @()
            return $true
        }
    }
    return $false
}

function Invoke-Python {
    param([string[]]$Arguments)
    & $script:PythonBin @script:PythonArgs @Arguments
}

function Ensure-Python {
    if (Find-Python) { return }
    Write-Log "No Python >= $MinPyMajor.$MinPyMinor found."
    $pkgManager = Get-PackageManager
    if (-not $pkgManager) {
        Fail 'python prerequisite' "Python >= $MinPyMajor.$MinPyMinor is required but was not found, and neither winget nor choco is available. Install Python manually (see https://www.python.org/downloads/) and re-run this script."
    }
    Write-Log "Installing Python via $pkgManager..."
    try {
        Install-Package -WingetId 'Python.Python.3.12' -ChocoId 'python' -PkgManager $pkgManager
    } catch {
        Fail 'python prerequisite' "Failed to install Python via $pkgManager. Install Python manually (see https://www.python.org/downloads/) and re-run this script."
    }
    if (-not (Find-Python)) {
        Fail 'python prerequisite' "Python installation via $pkgManager did not produce a usable Python >= $MinPyMajor.$MinPyMinor on PATH. Open a new shell and re-run, or install Python manually."
    }
}

# --- 2.4 Fetch source (clone or update) --------------------------------------
function Fetch-Source {
    New-Item -ItemType Directory -Force -Path $InstallDir | Out-Null
    if (Test-Path (Join-Path $SrcDir '.git')) {
        Write-Log "Existing install found, updating source in $SrcDir..."
        Invoke-Checked -Step 'git pull' `
            -FailMessage "Failed to update existing checkout at $SrcDir. Resolve manually (e.g. check for local changes) and re-run." `
            -Action { git -C $SrcDir pull --ff-only }
    } else {
        Write-Log "Cloning $RepoUrl into $SrcDir..."
        Invoke-Checked -Step 'git clone' `
            -FailMessage "Failed to clone $RepoUrl. Check your network connection and that the repository URL is correct." `
            -Action { git clone $RepoUrl $SrcDir }
    }
}

# --- 2.5 Create venv -----------------------------------------------------------
function Create-Venv {
    $venvPython = Join-Path $VenvDir 'Scripts\python.exe'
    if (Test-Path $venvPython) {
        Write-Log "Using existing virtual environment at $VenvDir."
        return
    }
    Write-Log "Creating virtual environment at $VenvDir..."
    Invoke-Checked -Step 'venv creation' `
        -FailMessage "Failed to create a virtual environment at $VenvDir." `
        -Action { Invoke-Python -Arguments @('-m', 'venv', $VenvDir) }
}

# --- 2.6 Install package into venv ---------------------------------------------
function Install-VllmCli {
    Write-Log "Installing vllm-cli and its dependencies into the virtual environment..."
    # Invoked as `python -m pip` (not pip.exe directly) so pip can safely
    # upgrade itself on Windows.
    $venvPython = Join-Path $VenvDir 'Scripts\python.exe'
    Invoke-Checked -Step 'pip install' `
        -FailMessage "Failed to upgrade pip/setuptools/wheel in $VenvDir." `
        -Action { & $venvPython -m pip install --upgrade pip setuptools wheel | Out-Null }
    Invoke-Checked -Step 'pip install' `
        -FailMessage "Failed to install vllm-cli from $SrcDir into $VenvDir." `
        -Action { & $venvPython -m pip install --upgrade $SrcDir }
}

# --- 2.7 Launcher shim -----------------------------------------------------------
function Write-Launcher {
    New-Item -ItemType Directory -Force -Path $BinDir | Out-Null
    $venvExe = Join-Path $VenvDir 'Scripts\vllm-cli.exe'
    $content = "@echo off`r`n`"$venvExe`" %*`r`n"
    Set-Content -Path $Launcher -Value $content -Encoding ASCII -NoNewline
}

# --- 2.8 Add bin dir to user PATH -------------------------------------------------
function Update-Path {
    $userPath = [Environment]::GetEnvironmentVariable('Path', 'User')
    $parts = @()
    if ($userPath) { $parts = $userPath -split ';' }
    if ($parts -contains $BinDir) {
        return
    }
    Write-Log "Adding $BinDir to your user PATH..."
    $newPath = if ($userPath) { "$userPath;$BinDir" } else { $BinDir }
    [Environment]::SetEnvironmentVariable('Path', $newPath, 'User')
    Write-Warn "PATH was updated. Open a new PowerShell session for 'vllm-cli' to be available."
}

function Main {
    Ensure-Git
    Ensure-Python
    Fetch-Source
    Create-Venv
    Install-VllmCli
    Write-Launcher
    Update-Path

    $venvExe = Join-Path $VenvDir 'Scripts\vllm-cli.exe'
    $installedVersion = try { & $venvExe --version 2>$null } catch { 'unknown' }
    if (-not $installedVersion) { $installedVersion = 'unknown' }
    Write-Log "Installed vllm-cli ($installedVersion) into $InstallDir"
    Write-Log "Command available at: $Launcher"
    Write-Log "Run 'vllm-cli --help' to get started (open a new shell first if PATH was just updated)."
}

Main
