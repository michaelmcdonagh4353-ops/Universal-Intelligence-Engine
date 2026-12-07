# REA comparison and verification matrix

This project is **not yet superior to REA in every category**. REA (Reverse Engineer Anything, [morluto/rea](https://github.com/morluto/rea)) provides an agent-facing workflow for native applications, JavaScript/Electron packages and runtime behaviour. UIE currently has bounded, offline static operations, not an equivalent full workflow.

| Capability | UIE currently verified by source-level tests | Competitive gap |
| --- | --- | --- |
| ELF/PE/Mach-O header metadata | Local read-only reports | Limited import/export/relocation analysis |
| PE/ELF section tables | Bounded section inspector | Full disassembly and control-flow reconstruction |
| APK/ZIP safety | Metadata, path traversal, name collisions, symlinks | No resource decompilation, Android app behavioural tracing |
| Binary comparisons | SHA-256, first differing byte, changed chunks | No semantic binary diff |
| Python source | AST functions/classes/imports/call references | No full interprocedural alias/data-flow analysis |
| Project inventory | Limited file scanning and source/ZIP findings | Limited formats and 500-file scan cap |
| MCP | Local stdio tools with workspace path restriction | No independently hardened sandbox |
| Dynamic application inspection | Not implemented | No debugger or behavioural instrumentation |
| JavaScript/Electron analysis | Not implemented | No comprehensive bundler/archive reconstruction |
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
