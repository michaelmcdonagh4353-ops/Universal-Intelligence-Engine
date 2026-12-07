# Release and comparison criteria

Universal Intelligence Engine is not a complete replacement for a specialist reverse-engineering system yet. One Rust file identifier and 99 narrowly scoped Python operations do not implement the full capabilities implied by their names.

## Implemented local workflow

The toolkit provides read-only metadata identification, SHA-256-based binary reports, ZIP/APK header and path audits, byte-by-byte binary comparison summaries, Python AST source reports, single-file investigation, and bounded project-wide inventory. The native Rust command exposes the analysis workflow and the Python MCP interface can restrict read access to an operator-designated directory.

## Requirements before an advanced release

1. Independent benchmarks against real authorised and open-source corpora, with reproducible fixtures and baseline results.
2. Thorough executable-section and symbol parsing, followed by documented format coverage.
3. Broader multi-language static analysis; measured correctness and false-positive rates.
4. In-process resource budgets, fuzz testing, memory and CPU quotas, and improved operational sandboxing.
5. Proper versioned reports, package signing, deployment documentation and acceptance tests.
6. Real implementation and testing of the full 100 advanced feature specifications, not just an example calculation for each.

## Safety and limitations

Never execute suspicious samples merely to determine their file type. Avoid inspecting others' software without permission. The current Python tools are not hardened against all hostile files, and workspace path checks are not a substitute for OS-level sandboxing. Never claim that passing smoke tests proves industry-leading performance.

## Completion definition

A capability is complete only after its detailed acceptance criteria, negative tests, security review, documentation and relevant cross-platform tests pass. Keep partial capabilities labelled partial until these conditions hold.
