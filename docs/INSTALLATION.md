# Install Universal Intelligence Engine

## Requirements

- Git to clone or update the public repository. No private-repository access is needed.
- Rust and Cargo to build and test the native CLI.
- Python 3.11 or newer on PATH: `python3` on macOS/Linux, `python` on Windows.

```sh
git clone https://github.com/michaelmcdonagh4353-ops/Universal-Intelligence-Engine.git
cd Universal-Intelligence-Engine
```

## macOS and Linux

From the repository directory:

```sh
bash install.sh
"$HOME/.agents/skills/universal-intelligence-engine/scripts/uie" report README.md
```

## Windows

From PowerShell in the repository directory:

```powershell
.\install.ps1
& "$HOME/.agents/skills/universal-intelligence-engine/scripts/uie.exe" report README.md
```

## Other skill directories

For Claude Code on macOS/Linux, run `bash install.sh "$HOME/.claude/skills"`.
For a project-local install, run `bash install.sh "$PWD/.agents/skills"`.
Windows PowerShell accepts a custom root with `.\install.ps1 -SkillDirectory PATH`.
Use the directory your client expects and restart or reload it if needed.

## Verification and scope

The installers run Rust tests, build the native CLI, copy the Python tooling and
skill files, and verify the installed commands. The final `report README.md`
command above checks that the executable can call Python and return a JSON report.
GitHub Actions tests the checkout and installed skill on macOS, Linux, and Windows;
client-specific skill discovery is not covered by those checks.

The [numbered catalogue](CATALOGUE.md) lists 100 records: one native file-signature
identifier and 99 callable Python operations marked **partial**. Partial means the
tool works within the scope described on its page, not that it implements the
full original proposal. For the named file-analysis commands and toolbox, see the
[README](../README.md).
