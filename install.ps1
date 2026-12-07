param(
    [string]$SkillDirectory = "$HOME/.agents/skills"
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Get-Command cargo -ErrorAction SilentlyContinue)) {
    throw "Install Rust and Cargo from https://rustup.rs"
}

cargo test --locked
if ($LASTEXITCODE -ne 0) { throw "Tests failed" }

cargo build --release --locked
if ($LASTEXITCODE -ne 0) { throw "Build failed" }

$Destination = Join-Path $SkillDirectory "universal-intelligence-engine"

New-Item -ItemType Directory -Force "$Destination/scripts" | Out-Null
New-Item -ItemType Directory -Force "$Destination/references" | Out-Null

Copy-Item "skills/universal-intelligence-engine/SKILL.md" $Destination -Force
Copy-Item "skills/universal-intelligence-engine/references/*" "$Destination/references" -Recurse -Force
Copy-Item "target/release/uie.exe" "$Destination/scripts/uie.exe" -Force

& "$Destination/scripts/uie.exe" list | Out-Null
if ($LASTEXITCODE -ne 0) { throw "Executable verification failed" }

Copy-Item "skills/universal-intelligence-engine/scripts/*.py" "$Destination/scripts/" -Force
if (Get-Command python -ErrorAction SilentlyContinue) {
    python "$Destination/scripts/engineering_extra.py" test
    if ($LASTEXITCODE -ne 0) { throw "Engineering operations verification failed" }
    python "$Destination/scripts/engineering_seven.py" test
    if ($LASTEXITCODE -ne 0) { throw "Seventh batch verification failed" }
    python "$Destination/scripts/engineering_six.py" test
    if ($LASTEXITCODE -ne 0) { throw "Sixth batch engineering verification failed" }
    python "$Destination/scripts/engineering_five.py" test
    if ($LASTEXITCODE -ne 0) { throw "Fifth batch engineering verification failed" }
    python "$Destination/scripts/engineering_four.py" test
    if ($LASTEXITCODE -ne 0) { throw "Engineering operations verification failed" }
    python "$Destination/scripts/engineering_next.py" test
    if ($LASTEXITCODE -ne 0) { throw "Engineering operations verification failed" }
    python "$Destination/scripts/binary_report.py" --test
    if ($LASTEXITCODE -ne 0) { throw "Binary reporting verification failed" }
    python "$Destination/scripts/wasm_sections.py" --test
    if ($LASTEXITCODE -ne 0) { throw "WebAssembly section verification failed" }
    python "$Destination/scripts/strings_report.py" --test
    if ($LASTEXITCODE -ne 0) { throw "String index verification failed" }
    python "$Destination/scripts/sections_report.py" --test
    if ($LASTEXITCODE -ne 0) { throw "Section metadata verification failed" }
    python "$Destination/scripts/dependency_inventory.py" --test
    if ($LASTEXITCODE -ne 0) { throw "Dependency inventory test failed" }
    python "$Destination/scripts/js_report.py" --test
    if ($LASTEXITCODE -ne 0) { throw "JS inventory failed" }
    python "$Destination/scripts/javascript_report.py" --test
    if ($LASTEXITCODE -ne 0) { throw "JS import report verification failed" }
    python "$Destination/scripts/project_report.py" --test
    if ($LASTEXITCODE -ne 0) { throw "Project scan verification failed" }
    if ($LASTEXITCODE -ne 0) { throw "Project report verification failed" }
    if ($LASTEXITCODE -ne 0) { throw "Project scanner verification failed" }
    python "$Destination/scripts/investigate.py" --test
    if ($LASTEXITCODE -ne 0) { throw "Investigation verification failed" }
    python "$Destination/scripts/investigate.py" --test
    if ($LASTEXITCODE -ne 0) { throw "Investigation verification failed" }
    python "$Destination/scripts/source_report.py" --test
    if ($LASTEXITCODE -ne 0) { throw "Source report verification failed" }
    python "$Destination/scripts/binary_compare.py" --test
    if ($LASTEXITCODE -ne 0) { throw "Binary comparison verification failed" }
    python "$Destination/scripts/archive_audit.py" --test
    if ($LASTEXITCODE -ne 0) { throw "Binary reporting verification failed" }
    python "$Destination/scripts/uie_tools.py" test
    if ($LASTEXITCODE -ne 0) { throw "Unified tool CLI verification failed" }
    python "$Destination/scripts/test_mcp.py"
    if ($LASTEXITCODE -ne 0) { throw "Engineering operations verification failed" }
}
Write-Host "Skill installed: $Destination"
