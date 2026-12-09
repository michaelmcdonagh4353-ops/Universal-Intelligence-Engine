# REA comparison and verification matrix

This is a scope comparison, not a benchmark or a claim of parity with
[REA (Reverse Engineer Anything)](https://github.com/morluto/rea).
UIE provides bounded, offline static analysis; the table lists what its own tests cover and what is out of scope.

| Capability | UIE currently verified by source-level tests | What UIE does not cover |
| --- | --- | --- |
| ELF/PE/Mach-O header metadata | Local read-only reports | Limited import/export/relocation analysis |
| PE/ELF section tables | Bounded section inspector | Full disassembly and control-flow reconstruction |
| Mach-O symbol table | Native Rust listing of stored symbol names for thin and universal files | No decompilation, symbol server, or stripped-source recovery |
| APK/ZIP safety | Metadata, path traversal, name collisions, symlinks | No resource decompilation, Android app behavioural tracing |
| Binary comparisons | SHA-256, first differing byte, changed chunks | No semantic binary diff |
| Python source | AST functions/classes/imports/call references | No full interprocedural alias/data-flow analysis |
| Project inventory | Limited file scanning and source/ZIP findings | Limited formats and 500-file scan cap |
| MCP | Local stdio tools with workspace path restriction | No independently hardened sandbox |
| Dynamic application inspection | Not implemented | No debugger or behavioural instrumentation |
| JavaScript/TypeScript import reporting | Implemented: `uie js-report` inventories static imports and recognizable literal import/require forms | Regex-based heuristics, not full syntax, runtime, or module resolution |
| Electron project reporting | Implemented: `uie electron-report` reports package metadata, IPC calls, routes, and source-map references | No bundler reconstruction, source-map resolution, or runtime tracing |
| Automatic faithful software rebuild | Not implemented | No validated end-to-end reconstruction |
| Agent reasoning | Simple tool exposure | No autonomous, evidence-calibrated reasoning engine |

## Rules for credible comparison

1. Use independently authored, authorised fixtures covering ELF, PE, Mach-O, WebAssembly, JavaScript, Python and archives.
2. Measure correctness against fixture ground truth. A smoke test alone does not establish accuracy.
3. Measure processing time and peak memory on identical hardware.
4. Test malformed files, huge declared sizes, symlinks and path traversal without executing samples.
5. Compare equivalent tasks and count unsupported operations as unsupported, not successes.
6. Do not claim superiority without published results and reproducible commands.

## Reproducible current validation

```sh
cargo test --locked
python3 skills/universal-intelligence-engine/scripts/uie_tools.py test
python3 skills/universal-intelligence-engine/scripts/test_mcp.py
python3 skills/universal-intelligence-engine/scripts/project_report.py --test
bash install.sh /tmp/uie-skill-test
```

Validation uses the standard library for the Python components, and GitHub Actions on macOS, Linux and Windows. The 99 registered Python capabilities are still *partial* implementations; do not count them as complete advanced engines.
