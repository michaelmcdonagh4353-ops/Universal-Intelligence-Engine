# UIE Toolbox

An offline command line for 50 separate operations on data, build records, dependency
metadata, and artifacts. It does not install dependencies, execute supplied project
code, contact a network service, or modify input files.

Run `uie toolbox list` for a machine-readable catalog with descriptions.
The second positional argument is always a JSON array of positional arguments.
Use `-` to read that array from standard input. Prefer standard input for sensitive
inputs so they do not appear in shell history or process arguments.

~~~sh
uie toolbox version-compare '["1.0.0-rc.2","1.0.0"]'
uie toolbox build-layers '[{"compile":[],"test":["compile"]}]'
uie toolbox multi-digest '["README.md",["sha256","sha512"]]' --workspace .
uie toolbox integrity-verify - --workspace . < args.json
~~~

The last example expects an argument array containing one manifest object, not a bare
manifest. File operations accept workspace-relative paths and reject linked paths;
that policy is not an OS sandbox. Keep the workspace stable during inspection.

| Group | Commands |
| --- | --- |
| Data | `json-canonical`, `json-pointer`, `json-merge-patch`, `json-to-jsonl`, `jsonl-to-json`, `csv-select`, `csv-sort`, `csv-profile`, `csv-inner-join`, `toml-to-json` |
| Integrity and text | `multi-digest`, `integrity-manifest`, `integrity-verify`, `duplicate-file-groups`, `unified-text-diff`, `normalize-newlines`, `inspect-encoding`, `normalize-unicode`, `text-metrics`, `repeated-lines` |
| Versions and dependencies | `version-compare`, `version-bump`, `release-notes`, `npm-lock-delta`, `cargo-lock-delta`, `npm-declared-delta`, `python-requirements-delta`, `spdx-inventory`, `cyclonedx-inventory`, `dependency-cycle` |
| Build and test | `build-layers`, `build-critical-path`, `test-shards`, `lcov-summary`, `junit-summary`, `junit-delta`, `reproducible-zip`, `zip-content-digests`, `benchmark-delta` |
| Privacy and operations | `env-key-inventory`, `env-key-delta`, `redact-fields`, `http-policy-summary`, `random-token`, `hmac-sign`, `hmac-verify`, `pseudonymize-values`, `log-level-counts`, `log-time-buckets`, `scrub-url-query` |

SBOMs contain only caller-supplied packages; they do not establish provenance or license
compliance. The HTTP summary is a metadata snapshot, not a website scanner. Dotenv tools
support single-line assignments and do not expand variables. JSON field and URL query
redaction match names case-insensitively; URL scrubbing also removes the entire fragment.
CSV sorting is text-based.
File digests are limited to 32 MiB per file and 128 MiB per set; CLI inputs are limited to
2 MiB and results to 8 MiB. ZIP inspection returns metadata without extracting files.

Run `python3 skills/universal-intelligence-engine/scripts/test_toolbox.py` from a checkout
for the functional tests. The Python entry point `toolbox.py` also works without compiling
the native UIE executable.
