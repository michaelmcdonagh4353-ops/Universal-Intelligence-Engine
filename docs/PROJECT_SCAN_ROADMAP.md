# Project scan status

`uie scan-project DIRECTORY` and MCP `uie_scan_project` are available. They produce
a bounded, read-only file inventory with SHA-256 digests and Python source metrics.
The scan excludes symlinks and common generated directories. Use `uie audit-archive`
or `uie investigate` for archive warnings; project scan does not validate all contents.

Future improvements include broader source-format coverage and independently benchmarked
performance on larger projects.
