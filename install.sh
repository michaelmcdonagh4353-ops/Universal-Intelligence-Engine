#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
BASE="${1:-$HOME/.agents/skills}"
DEST="$BASE/universal-intelligence-engine"

command -v cargo >/dev/null || {
    echo "Install Rust and Cargo first: https://rustup.rs"
    exit 1
}

cd "$ROOT"
cargo test --locked
cargo build --release --locked

mkdir -p "$DEST/scripts" "$DEST/references"
cp skills/universal-intelligence-engine/SKILL.md "$DEST/"
cp -R skills/universal-intelligence-engine/references/. "$DEST/references/"
cp target/release/uie "$DEST/scripts/uie"
chmod +x "$DEST/scripts/uie"
cp "$ROOT/skills/universal-intelligence-engine/scripts/engineering.py" "$DEST/scripts/"
cp "$ROOT/skills/universal-intelligence-engine/scripts/engineering_extra.py" "$DEST/scripts/"
cp "$ROOT/skills/universal-intelligence-engine/scripts/engineering_next.py" "$DEST/scripts/"
cp "$ROOT/skills/universal-intelligence-engine/scripts/engineering_four.py" "$DEST/scripts/"
cp "$ROOT/skills/universal-intelligence-engine/scripts/engineering_five.py" "$DEST/scripts/"
cp "$ROOT/skills/universal-intelligence-engine/scripts/engineering_six.py" "$DEST/scripts/"
cp "$ROOT/skills/universal-intelligence-engine/scripts/engineering_seven.py" "$DEST/scripts/"
cp "$ROOT/skills/universal-intelligence-engine/scripts/mcp_server.py" "$DEST/scripts/"
cp "$ROOT/skills/universal-intelligence-engine/scripts/test_mcp.py" "$DEST/scripts/"
cp "$ROOT/skills/universal-intelligence-engine/scripts/uie_tools.py" "$DEST/scripts/"
cp "$ROOT/skills/universal-intelligence-engine/scripts/binary_report.py" "$DEST/scripts/"
cp "$ROOT/skills/universal-intelligence-engine/scripts/archive_audit.py" "$DEST/scripts/"
cp "$ROOT/skills/universal-intelligence-engine/scripts/binary_compare.py" "$DEST/scripts/"
cp "$ROOT/skills/universal-intelligence-engine/scripts/source_report.py" "$DEST/scripts/"
cp "$ROOT/skills/universal-intelligence-engine/scripts/investigate.py" "$DEST/scripts/"
cp "$ROOT/skills/universal-intelligence-engine/scripts/project_report.py" "$DEST/scripts/"
cp "$ROOT/skills/universal-intelligence-engine/scripts/js_report.py" "$DEST/scripts/"
cp "$ROOT/skills/universal-intelligence-engine/scripts/javascript_report.py" "$DEST/scripts/"
cp "$ROOT/skills/universal-intelligence-engine/scripts/dependency_inventory.py" "$DEST/scripts/"
cp "$ROOT/skills/universal-intelligence-engine/scripts/sections_report.py" "$DEST/scripts/"
cp "$ROOT/skills/universal-intelligence-engine/scripts/strings_report.py" "$DEST/scripts/"
cp "$ROOT/skills/universal-intelligence-engine/scripts/wasm_sections.py" "$DEST/scripts/"
python3 "$DEST/scripts/engineering_extra.py" test
python3 "$DEST/scripts/engineering_next.py" test
python3 "$DEST/scripts/engineering_four.py" test
python3 "$DEST/scripts/engineering_five.py" test
python3 "$DEST/scripts/engineering_six.py" test
python3 "$DEST/scripts/engineering_seven.py" test
python3 "$DEST/scripts/test_mcp.py"
python3 "$DEST/scripts/uie_tools.py" test
python3 "$DEST/scripts/binary_report.py" --test
python3 "$DEST/scripts/archive_audit.py" --test
python3 "$DEST/scripts/binary_compare.py" --test
python3 "$DEST/scripts/source_report.py" --test
python3 "$DEST/scripts/investigate.py" --test
python3 "$DEST/scripts/project_report.py" --test
python3 "$DEST/scripts/js_report.py" --test
python3 "$DEST/scripts/javascript_report.py" --test
python3 "$DEST/scripts/dependency_inventory.py" --test
python3 "$DEST/scripts/sections_report.py" --test
python3 "$DEST/scripts/strings_report.py" --test
python3 "$DEST/scripts/wasm_sections.py" --test

"$DEST/scripts/uie" list >/dev/null

printf 'Skill installed: %s\n' "$DEST"
printf 'Executable: %s/scripts/uie\n' "$DEST"
