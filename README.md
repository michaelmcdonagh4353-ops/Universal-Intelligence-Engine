# Universal Intelligence Engine

A modular Rust and Python engineering toolkit with a registry of 100 proposed capabilities.

## Implementation status

- **1** initial Rust file-signature identifier (File Genome).
- **99** partial Python tools with bounded executable operations.
- **0** unimplemented registry entries. **This does not mean the 100 advanced engines are fully implemented.**

Partial tools are not complete implementations of their advanced original specifications.
See [the capability catalogue](docs/CATALOGUE.md) and registry/tools.json for exact scope.

## Requirements

- Rust and Cargo for the native CLI and skill installer.
- Python 3.11+ for the engineering modules and MCP stdio server.
- Git to clone or update this repository.

## Rust CLI

```sh
cargo test --locked
cargo run -- list
cargo run -- identify README.md
cargo run -- report README.md
cargo run -- status
cargo run -- run 032 '[0,0,2,3]'
cargo run -- test
```

File signature detection supports only common signatures and does not validate file structure.

## Unified engineering CLI

```sh
python3 skills/universal-intelligence-engine/scripts/uie_tools.py status
python3 skills/universal-intelligence-engine/scripts/uie_tools.py list
python3 skills/universal-intelligence-engine/scripts/uie_tools.py run 032 '[0,0,2,3]'
python3 skills/universal-intelligence-engine/scripts/uie_tools.py test
```

Operations have constrained inputs, limited format coverage and explicit limitations. Some operations read local files, and backup operation 099 writes a file.

## Install as an Agent Skill

macOS/Linux:

```sh
bash install.sh
```

Windows PowerShell:

```powershell
.\install.ps1
```

The installer builds and tests the Rust CLI and copies Python tools, the skill definition and capability references into the skill directory. The installed native `uie` executable supports `list`, `identify`, `status`, `run`, and `test` commands, delegating engineering operations to the bundled Python 3.11+ runtime. See [installation documentation](docs/INSTALLATION.md).

## MCP stdio interface

```sh
UIE_WORKSPACE="$PWD" python3 skills/universal-intelligence-engine/scripts/mcp_server.py
```

Configure an MCP client to launch that executable and set UIE_WORKSPACE to an authorised project directory. Local-file operations check workspace bounds. The backup-writing operation 099 is not exposed through MCP.

Use `uie report FILE` to generate a read-only, SHA-256-backed file-format report for ELF, PE, Mach-O, WebAssembly, ZIP and APK files. It reads file metadata without running or extracting executables. The MCP tool `uie_binary_report` requires the file to be inside `UIE_WORKSPACE`. This operation is more informative than the original header-only file identifier, but is not a full disassembler or decompiler.

The MCP server is experimental, not a hardened service, and must not be offered to untrusted clients. A compatible MCP client, the skill installer and the host operating system still require permissions and containment appropriate to the project.

## Verification

```sh
python3 skills/universal-intelligence-engine/scripts/engineering_extra.py test
python3 skills/universal-intelligence-engine/scripts/engineering_next.py test
python3 skills/universal-intelligence-engine/scripts/engineering_four.py test
python3 skills/universal-intelligence-engine/scripts/engineering_five.py test
python3 skills/universal-intelligence-engine/scripts/engineering_six.py test
python3 skills/universal-intelligence-engine/scripts/engineering_seven.py test
python3 skills/universal-intelligence-engine/scripts/uie_tools.py test
python3 skills/universal-intelligence-engine/scripts/test_mcp.py
cargo test --locked
```

CI checks the Rust and Python components on Linux, macOS and Windows. A passing smoke test does not demonstrate full production maturity.

## Roadmap

Full plugin isolation, deeper defensive tooling, advanced graphics and game engines, local AI model execution, a graphical desktop app and other proposed systems are not completed. We track implementation status honestly and incrementally.
