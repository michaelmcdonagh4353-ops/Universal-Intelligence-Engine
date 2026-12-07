param(
    [string]$SkillDirectory = "$HOME/.agents/skills"
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Get-Command cargo -ErrorAction SilentlyContinue)) {
    throw "Install Rust and Cargo from https://rustup.rs"
}

$Python = Get-Command python -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
if (-not $Python) {
    throw "Python 3.11 or newer is required on PATH as python. Installation verification cannot be skipped."
}
& $Python.Source -c "import sys; sys.exit(sys.version_info < (3, 11))"
if ($LASTEXITCODE -ne 0) { throw "Python 3.11 or newer is required on PATH as python" }

cargo test --locked
if ($LASTEXITCODE -ne 0) { throw "Tests failed" }

cargo build --release --locked
if ($LASTEXITCODE -ne 0) { throw "Build failed" }

$Destination = Join-Path $SkillDirectory "universal-intelligence-engine"

New-Item -ItemType Directory -Force "$Destination/scripts" | Out-Null
New-Item -ItemType Directory -Force "$Destination/references" | Out-Null

Copy-Item "LICENSE", "skills/universal-intelligence-engine/SKILL.md" $Destination -Force
Copy-Item "skills/universal-intelligence-engine/references/*" "$Destination/references" -Recurse -Force
Copy-Item "target/release/uie.exe" "$Destination/scripts/uie.exe" -Force

& "$Destination/scripts/uie.exe" list | Out-Null
if ($LASTEXITCODE -ne 0) { throw "Executable verification failed" }

Copy-Item "skills/universal-intelligence-engine/scripts/*.py" "$Destination/scripts/" -Force
$Verification = [ordered]@{
    "engineering_extra.py" = @("test")
    "engineering_seven.py" = @("test")
    "engineering_six.py" = @("test")
    "engineering_five.py" = @("test")
    "engineering_four.py" = @("test")
    "engineering_next.py" = @("test")
    "binary_report.py" = @("--test")
    "wasm_sections.py" = @("--test")
    "strings_report.py" = @("--test")
    "sections_report.py" = @("--test")
    "dependency_inventory.py" = @("--test")
    "js_report.py" = @("--test")
    "javascript_report.py" = @("--test")
    "project_report.py" = @("--test")
    "investigate.py" = @("--test")
    "source_report.py" = @("--test")
    "binary_compare.py" = @("--test")
    "archive_audit.py" = @("--test")
    "uie_tools.py" = @("test")
    "test_mcp.py" = @()
    "test_defensive.py" = @()
    "test_toolbox.py" = @()
}
foreach ($Script in $Verification.Keys) {
    $CheckArguments = $Verification[$Script]
    & $Python.Source (Join-Path "$Destination/scripts" $Script) @CheckArguments
    if ($LASTEXITCODE -ne 0) { throw "Installed skill verification failed: $Script" }
}
Write-Host "Skill installed: $Destination"
