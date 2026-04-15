$ErrorActionPreference = "Stop"

# PowerShell script to create venv, activate it, and install requirements

$venvDir = "venv"
$reqFile = "requirements.txt"

function Invoke-NativeCommand {
    param(
        [Parameter(Mandatory = $true)]
        [string]$FilePath,

        [string[]]$Arguments = @(),

        [Parameter(Mandatory = $true)]
        [string]$FailureMessage
    )

    & $FilePath @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "$FailureMessage (exit code $LASTEXITCODE)."
    }
}

function Create-Venv {
    Write-Host "Creating Python virtual environment..." -ForegroundColor Cyan
    Invoke-NativeCommand -FilePath "python" -Arguments @("-m", "venv", $venvDir) -FailureMessage "Failed to create virtual environment"

    $venvPython = Join-Path -Path $venvDir -ChildPath "Scripts\python.exe"
    if (-not (Test-Path $venvPython)) {
        throw "Virtual environment was not created correctly at '$venvDir'."
    }

    Write-Host "Virtual environment created." -ForegroundColor Green
}

function Install-Requirements {
    Write-Host "Installing requirements from $reqFile ..." -ForegroundColor Cyan
    $pipPath = Join-Path -Path $venvDir -ChildPath "Scripts\pip.exe"

    if (-not (Test-Path $pipPath)) {
        throw "pip executable not found at '$pipPath'. Create the virtual environment first."
    }

    Invoke-NativeCommand -FilePath $pipPath -Arguments @("install", "-r", $reqFile) -FailureMessage "Failed to install requirements from $reqFile"
    Write-Host "Requirements installed." -ForegroundColor Green
}

function Activate-Venv {
    $activateScript = Join-Path -Path $venvDir -ChildPath "Scripts\Activate.ps1"
    if (-not (Test-Path $activateScript)) {
        throw "Activation script not found at '$activateScript'."
    }

    Write-Host "`nActivating venv..." -ForegroundColor Cyan
    . $activateScript
    Write-Host "Virtual environment activated." -ForegroundColor Green
}

try {
    # 1. Create venv if not exists
    if (-Not (Test-Path $venvDir)) {
        Create-Venv
    } else {
        Write-Host "Virtual environment already exists." -ForegroundColor Yellow
    }

    # 2. Check for requirements.txt
    if (Test-Path $reqFile) {
        Install-Requirements
    } else {
        Write-Host "No requirements.txt found. Creating one..." -ForegroundColor Yellow
        "# Add your dependencies here" | Out-File -FilePath $reqFile -Encoding UTF8
        Write-Host "$reqFile created." -ForegroundColor Green
    }

    # 3. Activate venv
    Activate-Venv
    Write-Host "`nSetup completed. You're now inside the virtual environment!" -ForegroundColor Green
}
catch {
    Write-Host "`nSetup failed: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
