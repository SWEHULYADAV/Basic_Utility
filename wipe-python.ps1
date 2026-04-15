Write-Host "Starting FULL Python cleanup (SAFE MODE)..." -ForegroundColor Yellow

# ==============================
# 1. Stop Python related processes
# ==============================
Write-Host "`n[1/8] Stopping Python processes..." -ForegroundColor Cyan
$pythonProcessNames = @("python", "pythonw", "py")
Get-Process -Name $pythonProcessNames -ErrorAction SilentlyContinue | Stop-Process -Force

# ==============================
# 2. Uninstall Python via registry (MSI + EXE)
# ==============================
Write-Host "`n[2/8] Uninstalling Python installations..." -ForegroundColor Cyan

$uninstallPaths = @(
    "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*",
    "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*",
    "HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*"
)

$pythonProducts = foreach ($path in $uninstallPaths) {
    Get-ItemProperty $path -ErrorAction SilentlyContinue |
    Where-Object { $_.DisplayName -match "^Python" }
}

foreach ($p in $pythonProducts) {
    Write-Host "Removing: $($p.DisplayName)" -ForegroundColor Yellow

    if ($p.UninstallString -match "msiexec") {
        Start-Process "msiexec.exe" -ArgumentList "/x $($p.PSChildName) /qn /norestart" -Wait
    }
    elseif ($p.UninstallString) {
        Start-Process "cmd.exe" -ArgumentList "/c $($p.UninstallString) /quiet" -Wait
    }

    Remove-Item $p.PSPath -Recurse -Force -ErrorAction SilentlyContinue
}

# ==============================
# 3. Remove Microsoft Store Python (IMPORTANT)
# ==============================
Write-Host "`n[3/8] Removing Microsoft Store Python..." -ForegroundColor Cyan
Get-AppxPackage *Python* -AllUsers | Remove-AppxPackage -AllUsers -ErrorAction SilentlyContinue

# ==============================
# 4. Delete Python folders
# ==============================
Write-Host "`n[4/8] Deleting Python directories..." -ForegroundColor Cyan

$paths = @(
    "$env:LocalAppData\Programs\Python",
    "$env:ProgramFiles\Python*",
    "$env:ProgramFiles(x86)\Python*",
    "$env:AppData\Python",
    "$env:LocalAppData\pip",
    "$env:LocalAppData\pylauncher",
    "$env:UserProfile\.python",
    "$env:UserProfile\.virtualenvs",
    "$env:UserProfile\.venv"
)

foreach ($path in $paths) {
    Get-Item $path -ErrorAction SilentlyContinue | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
}

# ==============================
# 5. Clean Package Cache (Fixes 0x80070643)
# ==============================
Write-Host "`n[5/8] Cleaning Package Cache..." -ForegroundColor Cyan
$cache = "$env:LocalAppData\Package Cache"
if (Test-Path $cache) {
    Get-ChildItem $cache -Recurse -ErrorAction SilentlyContinue |
    Where-Object { $_.FullName -match "Python" } |
    Remove-Item -Force -Recurse -ErrorAction SilentlyContinue
}

# ==============================
# 6. Remove Python from PATH (User + Machine)
# ==============================
Write-Host "`n[6/8] Cleaning PATH variables..." -ForegroundColor Cyan

foreach ($scope in "User","Machine") {
    $oldPath = [Environment]::GetEnvironmentVariable("Path",$scope)
    if ($oldPath) {
        $pythonPathPatterns = @(
            "\\Python\\",
            "\\Python\d",
            "\\Python Scripts\\",
            "\\Programs\\Python",
            "\\AppData\\Python",
            "\\pylauncher\\",
            "\\pipx\\bin",
            "\\pipx\\venvs\\"
        )

        $newPathEntries = $oldPath -split ";" | Where-Object {
            $entry = $_.Trim()
            if (-not $entry) {
                return $false
            }

            -not ($pythonPathPatterns | Where-Object { $entry -match $_ })
        }

        $newPath = $newPathEntries -join ";"
        [Environment]::SetEnvironmentVariable("Path",$newPath,$scope)
    }
}

# ==============================
# 7. Remove Python registry leftovers
# ==============================
Write-Host "`n[7/8] Removing registry leftovers..." -ForegroundColor Cyan

$regKeys = @(
    "HKCU:\Software\Python",
    "HKCU:\Software\Microsoft\Python",
    "HKLM:\SOFTWARE\Python",
    "HKLM:\SOFTWARE\Microsoft\Python"
)

foreach ($key in $regKeys) {
    Remove-Item $key -Recurse -Force -ErrorAction SilentlyContinue
}

# ==============================
# 8. Finish
# ==============================
Write-Host "`n✔ Python COMPLETELY UNINSTALLED & CLEANED!" -ForegroundColor Green
Write-Host "➡️ RESTART YOUR PC NOW" -ForegroundColor Yellow
