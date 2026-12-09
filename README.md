# Universal Intelligence Engine

An offline toolkit for inspecting files and projects without executing the code you inspect.
Start with archive metadata, byte-level comparisons, hashes, Python source reports,
or project inventory. The separate toolbox covers integrity manifests, lockfile diffs,
test report summaries, and other engineering utilities.

## One-command install on macOS and Linux

With Git, curl, Python 3.11+ and Rust/Cargo installed, paste this line into Terminal:

```bash
(installer=$(curl -fsSL https://raw.githubusercontent.com/michaelmcdonagh4353-ops/Universal-Intelligence-Engine/8e0c112a59387b29767fce80e09f80c310b788fc/scripts/quick-install.sh) && bash -c "$installer")
```

This downloads a pinned installer, builds the latest `main`, runs the existing installer checks and prints the full path to `uie`. No sudo or shell profile changes are needed. Running it again updates the installed skill. Optional REA checkout features require the source installation described below.

| If you want to… | Start with |
| --- | --- |
| Understand one file | `uie investigate FILE` |
| Inspect Mach-O symbol names in an executable you’re authorised to analyse | `uie native-symbols FILE` |
| Check archive metadata | `uie audit-archive FILE` |
| Compare two binaries | `uie compare BEFORE AFTER` |
| Inventory a project | `uie scan-project DIRECTORY` |
| Inspect JS imports or Electron IPC references | `uie js-report DIRECTORY` or `uie electron-report DIRECTORY` |
| Compare lockfiles, make integrity manifests, or summarize tests | [The 50-command toolbox](docs/TOOLBOX.md) |

The [numbered catalogue](docs/CATALOGUE.md) is separate. It documents one native
file-signature identifier and 99 bounded Python operations. A **partial** entry is
callable for its stated scope; it is not a complete implementation of the original
proposal. Numeric IDs are unchanged. See the [agent guide](skills/universal-intelligence-engine/SKILL.md)
for command selection or run `python3 scripts/generate_catalogue.py --check` to verify
the generated references.

## Game porting tools

Run `uie gameport list` for 21 commands covering package inspection, asset conversion, scene reconstruction, Android builds and port comparisons. See the [input formats and examples](docs/GAMEPORT.md).

## REA source code

The complete [REA project](https://github.com/michaelmcdonagh4353-ops/rea) is included as a Git submodule at [vendor/rea](vendor/rea). To download its files into an existing checkout, run `git submodule update --init --recursive` from this repository. For a fresh checkout, use `git clone --recurse-submodules`. REA keeps its own Git history, setup instructions, MIT licence, and third-party notices. The UIE investigation report now uses REA for ELF and PNG header checks. Other REA tools retain their separate interface.

## Investigate a file or open the desktop viewer

From a source checkout, run `cargo run -- investigate FILE` for JSON, or
`cargo run -- desktop` to choose a file in a local window (requires Python with Tk).
You can also launch the viewer with `python3 skills/universal-intelligence-engine/scripts/desktop.py`.
No upload or web service is involved.

With Node.js 24 and the REA submodule present, ELF and PNG reports include
`analyses.rea_header`. The pinned REA reader receives at most 64 bytes. For an
ELF it reports fields such as OS ABI and machine. For a PNG it checks the IHDR
checksum and dimensions. A valid header does not validate the complete file.
If REA is unavailable the basic report still works. Installed skill copies
without the checkout do not include the Node bridge. WebAssembly section
reports work without Node. The MCP server does not start this optional bridge.

For a quick native comparison, run `cargo run -- byte-diff LEFT RIGHT`.
It counts byte positions that differ, including trailing bytes, and gives the
first differing offset (starting at zero). This command streams both files in
Rust and does not require Python. Use `uie compare` for the fuller hash report.

See [running MCP in a container](docs/MCP_CONTAINER.md) for an optional restricted deployment.

## Quick start

Install Git, Python 3.11 or newer, and the Rust toolchain with Cargo. Ensure
`python3` is on PATH on macOS/Linux or `python` is on PATH on Windows. Rust and
Cargo are needed for the native build and skill installer, not the Python-only CLI.

```sh
git clone https://github.com/michaelmcdonagh4353-ops/Universal-Intelligence-Engine.git
cd Universal-Intelligence-Engine
```

Run this against an existing Python file in the checkout:

```sh
cargo run --locked -- source-report tests/test_static_parsers.py
```

Actual output excerpt (the full report also includes the source hash, imports,
definitions, and approximate calls):

```json
{
  "metrics": {
    "async_functions": 0,
    "calls": 25,
    "classes": 0,
    "functions": 1,
    "imports": 8,
    "lines": 46
  }
}
```

Later sections use `uie` as shorthand for the installed executable. Use the full
path shown below, or replace `uie` with `cargo run --locked --` from the checkout.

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
"$HOME/.agents/skills/universal-intelligence-engine/scripts/uie" report README.md
```

Windows PowerShell:

```powershell
.\install.ps1
& "$HOME/.agents/skills/universal-intelligence-engine/scripts/uie.exe" report README.md
```

The installer builds and tests the Rust CLI and copies Python tools, the skill definition and capability references into the skill directory. The installed native `uie` executable supports `list`, `identify`, `status`, `run`, and `test` commands, delegating engineering operations to the bundled Python 3.11+ runtime. See [installation documentation](docs/INSTALLATION.md).

## MCP stdio interface

```sh
UIE_WORKSPACE="$PWD" python3 skills/universal-intelligence-engine/scripts/mcp_server.py
```

Configure an MCP client to launch that executable and set UIE_WORKSPACE to an authorised project directory. Local-file operations check workspace bounds. The backup-writing operation 099 is not exposed through MCP. The stdio server rejects request lines over 8 MiB and limits tool results to 4 MB before wrapping them in JSON-RPC.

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

CI checks the Rust and Python components on Linux, macOS, and Windows. It also
runs seeded mutation tests over valid PE, ELF, WebAssembly, ZIP, Python, JSON,
and TOML fixtures, plus malformed MCP frames and mixed tool calls. To run a
larger reproducible sample locally:

```sh
python3 tests/fuzz_inputs.py --seed 0xC0FFEE --rounds 1000
```

These bounded tests complement the regression suites; they do not demonstrate
production maturity or exhaust malformed-input coverage.

## Roadmap

Full plugin isolation, deeper defensive tooling, advanced graphics and game engines, local AI model execution, a graphical desktop app and other proposed systems are not completed. We track implementation status honestly and incrementally.

## Read-only analysis workflow

The following commands are designed for local files you own or have permission to analyse. They do not execute input binaries or extract archives.

```sh
uie report PATH                 # SHA-256-backed ELF/PE/Mach-O/WASM/ZIP/APK metadata
uie audit-archive ZIP_OR_APK    # archive path, duplicate name, symlink and size warning checks
uie compare BEFORE AFTER       # binary change location, changed chunks and file hashes
uie source-report PYTHON_FILE  # Python AST definitions, imports and approximate call graph
uie investigate FILE           # automatic safe format/source/archive report
```

Reports are machine-readable JSON. SHA-256 values identify the exact input bytes. Archive audit checks metadata, not CRC or decompressed file contents. Static source analysis cannot resolve dynamic calls. Binary comparison is byte-level and not equivalent to decompilation, interactive debugging or behavioural equivalence. MCP exposure requires `UIE_WORKSPACE` and rejects out-of-workspace file paths. These safeguards are limited to the program's own checks and are not OS-level sandboxing.

## Comparison criteria

A claim of outperforming another tool requires reproducible benchmark datasets, an identical permitted test scope, feature-by-feature comparisons, measured accuracy and speed, and security tests. No across-the-board superiority claim is made here. The 99 partial capability implementations remain partial.

## One-command investigation

`uie investigate FILE` generates a structured read-only report with the file's SHA-256 digest and available format metadata. Python files additionally receive an AST definition/call report; ZIP and APK files receive an archive risk-marker audit. No input is executed or extracted. `uie investigate FILE` is also available through the workspace-scoped MCP tool `uie_investigate`.

The implementation currently focuses on deterministic static analysis. It does not reproduce commercial reverse-engineering products, decrypt DRM, reconstruct full original source, or guarantee application-level equivalence. Full advanced engines in the capability catalogue remain outside this release's verified scope.

## Read-only project-wide scan

Run `uie scan-project DIRECTORY` to build a deterministic JSON inventory of a local project. It records file SHA-256 digests, Python source-code metrics and a project inventory hash. It excludes common generated folders and symlinks, and limits the scan to 500 files, 128 MiB overall and 8 MiB per file. The equivalent MCP operation is `uie_scan_project`, restricted to `UIE_WORKSPACE`.

The project scanner does not analyse executable behaviour, run code, perform vulnerability exploitation or replace specialised reverse-engineering tools. The 100 registered capability areas are still mostly partial implementations.

See [release readiness and outstanding acceptance criteria](docs/RELEASE_READINESS.md) before treating the platform as feature-complete.

## Downloadable cross-platform skill bundles

Successful GitHub Actions runs now upload the **installed and tested skill directory** as a build artifact, with separate macOS, Linux and Windows versions. Open the latest successful `Rust CI` run in the Actions tab and download the artifact named `uie-skill-<OS>-<ARCH>`. The archive contains the native `uie` executable, Python tools, the SKILL.md instructions and references. Python 3.11+ is required for the analysis operations; artifact availability follows the workflow retention settings.

Artifacts are developer builds, not signed installers or production-ready universal applications. A green CI run proves the tested workflows passed, not parity with REA or full implementation of all advanced capabilities.

## Reproducible performance smoke benchmark

Run `python3 benchmarks/benchmark_static_analysis.py --rounds 8` to measure median local latency on fixed Python, ZIP and small-project fixtures. It validates deterministic results and produces a machine-readable report. These numbers are **not** a comparison with REA: no competitor implementation, dataset or equivalent test configuration has been measured. Hardware, platform and representative user files materially affect real-world speed.

## Bounded printable-string inspection

Run `uie strings FILE` to index printable ASCII and UTF-16LE strings in an authorised local file. The report includes byte offsets, encodings and a SHA-256 file fingerprint. Long strings and large files are bounded; simple credential-related patterns are redacted by default. Redaction is heuristic and **cannot guarantee private information is removed**. Inspect results before sharing. The `uie_strings_report` MCP operation uses the same approved `UIE_WORKSPACE` restrictions.

This is read-only string indexing, **not** disassembly, decompilation, DRM removal or runtime tracing.

## WebAssembly static section analysis

Run `uie wasm-sections MODULE.wasm` to inventory WebAssembly binary format v1 section IDs, names, offsets, sizes and declared item counts. It reports a SHA-256 fingerprint and rejects truncated or out-of-bounds section lengths. This remains a metadata parser: it does not disassemble Wasm instructions, recover original sources, or execute modules. The same function is exposed through workspace-scoped MCP as `uie_wasm_sections`.

`python3 tests/test_static_parsers.py` runs a deterministic malformed-input corpus for binary, ELF/PE section and Wasm parsers. These tests supplement, but do not replace, fuzzing and a professional security review.

## Native Mach-O symbol inventory

Use `uie native-symbols FILE` on an authorised local macOS executable, library,
or object file. If you have a macOS `.app` bundle, pass its executable under
`Contents/MacOS/`, not the bundle directory. The command is implemented in Rust
and does not require Python, external analysis tools, or a network connection.

The JSON lists each architecture slice, whether it declares a symbol table, and up
to 1,000 sampled entries per slice. It reports defined and undefined names when
present. Stripped files may have no names to report. The command accepts thin and
universal Mach-O files up to 128 MiB. It does not recover original source, attach
a debugger, or run the file. For other binary formats, start with `uie report FILE`.

## Offline dependency inventory

Run `uie dependencies DIRECTORY` to inventory declared dependencies in `pyproject.toml`, `Cargo.toml`, and `package.json`. The report includes SHA-256 digests of the manifests and their declared requirements. It does not resolve transitive packages, contact package registries, test vulnerabilities, or verify licenses. The same operation is available as `uie_dependency_inventory` through a workspace-scoped MCP client.

## PE and ELF section metadata in unified investigation

For files recognized as PE or ELF, `uie investigate FILE` now attempts bounded section-table analysis in addition to header inspection. Invalid or incomplete section tables produce a warning rather than executing the file. Full assembly disassembly, decompilation and dynamic tracing remain out of scope.


### Toolbox

Run `uie toolbox list` to discover 50 offline tools for data conversion, artifact
integrity, dependency and release work, build analysis, and privacy. See the
[toolbox guide](docs/TOOLBOX.md) for commands, examples, and limits.

## Licence

Universal Intelligence Engine is released under the [MIT License](LICENSE).
This licence does not change the terms for third-party material you use with the toolkit.
