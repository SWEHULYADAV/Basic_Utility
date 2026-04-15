# PowerShell script to create venv, activate it, and install requirements

$venvDir = "venv"
$reqFile = "requirements.txt"

function Create-Venv {
    Write-Host "Creating Python virtual environment..." -ForegroundColor Cyan
    python -m venv $venvDir
    Write-Host "Virtual environment created." -ForegroundColor Green
}

function Install-Requirements {
    Write-Host "Installing requirements from $reqFile ..." -ForegroundColor Cyan
    $pipPath = Join-Path -Path $venvDir -ChildPath "Scripts\pip.exe"
    & $pipPath install -r $reqFile
    Write-Host "Requirements installed." -ForegroundColor Green
}

function Activate-Venv {
    $activateScript = Join-Path -Path $venvDir -ChildPath "Scripts\Activate.ps1"
    Write-Host "`nActivating venv..." -ForegroundColor Cyan
    & $activateScript
}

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
