# Release readiness and competitive evaluation

## Verified foundation

The repository provides 100 registered capability areas: one initial native Rust file-type identifier and 99 bounded Python operations. The registry must not be interpreted as 100 complete advanced engines.

The integrated read-only analysis commands include:

- `uie investigate FILE`: unified format, source and archive report.
- `uie report FILE`: SHA-256-backed ELF, PE, Mach-O, WebAssembly, ZIP and APK metadata.
- `uie audit-archive FILE`: ZIP entry names, collisions, symlinks and compression warning indicators without extraction.
- `uie compare LEFT RIGHT`: byte-level differences, first differing byte and hash-backed chunk evidence.
- `uie source-report FILE`: Python AST imports, definitions and approximate call relationships without execution.
- `uie scan-project DIRECTORY`: bounded recursive source and file inventory that skips symlinks and generated directories.

The unified Rust CLI invokes the Python analysis runtime. The MCP server applies `UIE_WORKSPACE` checks to tools requiring local file access, but this is not a substitute for an operating-system sandbox.

## What is not complete

- Full static disassembly, control-flow recovery, decompilation and debugger integration.
- Electron, native desktop, Android and game-engine resource reconstruction.
- Runtime instrumentation, provenance-aware semantic equivalence and multi-language code analysis.
- Hardened sandboxing, full fuzz coverage, signed releases and independently validated security assurances.
- Fully implemented advanced engines for the remaining 99 capability names.

## Acceptance gates before calling it better than another system

1. Use the same authorised datasets and hardware for both systems.
2. Publish a reproducible set of format parsing, correctness and failure-handling tests.
3. Measure supported-format coverage, false positives, false negatives, time, memory usage, and output consistency.
4. Fuzz all archive and binary parsers with truncation, malformed headers and oversized metadata.
5. Verify the native executable, Python installation and MCP agent use on Linux, Windows and macOS.
6. Audit dependency licenses, secrets, documentation and release artifacts before making the repository public.
7. Do not claim superiority without measured comparative results.

## Current supported release label

**Development preview**. Passing cross-platform CI shows the covered tests work, not that the platform is feature-complete or more capable than specialist reverse-engineering tools.

## Proposed retirement candidates

Consider deprecating these first; this list does not change their availability:

| ID | Operation | Why retire it |
| --- | --- | --- |
| 019 | Porting metadata summary | Echoes the target and filename extension; it does not inspect compatibility. |
| 018 | Framework migration metadata summary | Keeps a few metadata fields and marks migration manual. |
| 013 | Application module manifest | Validates a name and sorts and deduplicates module names supplied by the caller. |
| 011 | Feature specification scaffold | Numbers a supplied list; it does not add requirements or build the features. |
| 081 | Test fixture formatter | Rewraps supplied inputs and expected results without stronger validation. |

Keep their current IDs, outputs, and MCP names during deprecation. Announce changes
before removing any from public interfaces, keep retired IDs reserved, and do not
reuse them for unrelated operations. Prefer tools that perform real inspection or
calculation even if their scope is small.
