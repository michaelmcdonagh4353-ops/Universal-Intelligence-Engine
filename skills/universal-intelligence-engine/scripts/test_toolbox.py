#!/usr/bin/env python3
"""Exercise every public toolbox operation and the standalone entrypoint."""
import base64
import codecs
from contextlib import redirect_stderr, redirect_stdout
import csv
import hashlib
import hmac
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch
import zlib

import toolbox

tested = set()


def run(name, *args, workspace=None):
    result = toolbox.invoke(name, list(args), workspace)
    tested.add(name)
    return result


def raises(operation, *args, **kwargs):
    try:
        toolbox.invoke(operation, list(args), **kwargs)
    except (ValueError, KeyError):
        return
    raise AssertionError(f"Unexpected success: {operation}")


assert run("json-canonical", {"z": 2, "a": 1}) == '{"a":1,"z":2}'
assert run("json-pointer", {"a/b": {"~": [7]}}, "/a~1b/~0/0") == 7
raises("json-pointer", {"a": 1}, "/a~2")
assert run("json-merge-patch", {"keep": 3, "obj": {"old": 1}}, {"obj": {"old": None, "new": 2}}) == {
    "keep": 3, "obj": {"new": 2}}
assert run("json-to-jsonl", [{"x": 1}, False]) == '{"x":1}\nfalse\n'
assert run("jsonl-to-json", '"a\u2028b"\n\n{"x":1}\n') == ["a\u2028b", {"x": 1}]

table = "id,team\n2,blue\n1,red\n3,\n"
assert run("csv-select", table, ["team", "id"]) == "team,id\r\nblue,2\r\nred,1\r\n,3\r\n"
assert run("csv-sort", table, ["id"]) == "id,team\r\n1,red\r\n2,blue\r\n3,\r\n"
assert run("csv-profile", table)["columns"]["team"] == {"blank": 1, "distinct_nonblank": 2}
joined = run("csv-inner-join", table, "id,office\n2,London\n4,Paris\n", "id")
assert list(csv.reader(io.StringIO(joined))) == [["id", "team", "office"], ["2", "blue", "London"]]
raises("csv-inner-join", table, "id,team\n2,green\n", "id")
assert run("toml-to-json", "released=2026-12-07\n[tool]\nenabled=true") == {
    "released": "2026-12-07", "tool": {"enabled": True}}

with tempfile.TemporaryDirectory() as temp:
    root = Path(temp)
    (root / "a.bin").write_bytes(b"abc")
    (root / "b.bin").write_bytes(b"abc")
    (root / "c.bin").write_bytes(b"xyz")
    expected = hashlib.sha256(b"abc").hexdigest()
    actual = run("multi-digest", "a.bin", workspace=root)
    assert actual["bytes"] == 3
    assert actual["digests"] == {k: hashlib.new(k, b"abc").hexdigest() for k in ("sha256", "sha512", "blake2b")}
    raises("multi-digest", "../outside.bin", workspace=root)
    manifest = run("integrity-manifest", ["b.bin", "a.bin", "c.bin"], workspace=root)
    assert manifest["files"]["a.bin"] == {"bytes": 3, "sha256": expected}
    assert run("duplicate-file-groups", ["c.bin", "b.bin", "a.bin"], workspace=root) == [
        {"bytes": 3, "sha256": expected, "paths": ["a.bin", "b.bin"]}]
    assert run("integrity-verify", manifest, workspace=root)["ok"]
    (root / "b.bin").unlink()
    (root / "c.bin").write_bytes(b"new")
    assert run("integrity-verify", manifest, workspace=root) == {
        "ok": False, "files": {"a.bin": "match", "b.bin": "unavailable", "c.bin": "changed"}}

assert "-old\n+new\n" in run("unified-text-diff", "old\n", "new\n")
assert "No newline at end of file" in run("unified-text-diff", "a", "a\n")
assert run("normalize-newlines", "a\rb\r\nc\n", "crlf") == "a\r\nb\r\nc\r\n"
encoded = base64.b64encode(codecs.BOM_UTF16_LE + "ok".encode("utf-16-le")).decode()
assert run("inspect-encoding", encoded) == {"encoding": "utf-16-le", "bom": True, "valid": True}
assert not run("inspect-encoding", "/w==")["valid"]
assert run("normalize-unicode", "e\u0301") == "é"
assert run("text-metrics", "é x\nz") == {"characters": 5, "utf8_bytes": 6, "words": 3,
                                        "lines": 2, "longest_line": 3}
assert run("repeated-lines", "x\ny\nx") == [{"line": "x", "count": 2}]

assert run("version-compare", "1.0.0-rc.2", "1.0.0-rc.10") == -1
assert run("version-compare", "1.0.0+left", "1.0.0+right") == 0
assert run("version-compare", "1.0.0", "1.0.0-rc.2") == 1
raises("version-compare", "1.0.0-02", "1.0.0")
assert run("version-bump", "2.1.4", "minor") == "2.2.0"
assert run("release-notes", ["feat(ui): Add panel", "fix!: Change format", "Refactor"]) == {
    "feat": ["Add panel"], "breaking": ["Change format"], "other": ["Refactor"]}

def npm(version):
    return {"lockfileVersion": 3, "packages": {"": {}, "node_modules/demo": {"version": version}}}


assert run("npm-lock-delta", npm("1"), npm("2"))["changed"]["node_modules/demo"]["to"]["version"] == "2"
cargo = 'version=3\n[[package]]\nname="demo"\nversion="1.0.0"\n'
assert run("cargo-lock-delta", cargo, cargo.replace("1.0.0", "2.0.0"))["changed"]["demo"]["to"][0]["version"] == "2.0.0"
assert run("npm-declared-delta", {"dependencies": {"demo": "^1"}}, {})["dependencies"]["removed"] == {"demo": "^1"}
assert run("python-requirements-delta", '[project]\ndependencies=["demo>=1"]\n',
           '[project]\ndependencies=["demo>=2"]\n')["base"] == {"added": ["demo>=2"], "removed": ["demo>=1"]}
records = [{"name": "component", "version": "1.2.3"}]
spdx = run("spdx-inventory", "demo", "https://example.com/unique-spdx", "2026-12-07T00:00:00Z", records)
assert spdx["relationships"][0]["relatedSpdxElement"] == spdx["packages"][0]["SPDXID"]
assert run("cyclonedx-inventory", records)["components"] == [
    {"type": "library", "name": "component", "version": "1.2.3", "bom-ref": "component-1"}]

assert run("dependency-cycle", {"a": ["b"], "b": ["a"], "c": ["b"]}) == ["a", "b", "a"]
graph = {"compile": ["lint"], "lint": [], "pack": ["compile"], "test": ["compile"]}
assert run("build-layers", graph) == [["lint"], ["compile"], ["pack", "test"]]
raises("build-layers", {"a": ["a"]})
assert run("build-critical-path", graph, {"compile": 4, "lint": 1, "pack": 2, "test": 5}) == {
    "duration": 10, "path": ["lint", "compile", "test"]}
shards = run("test-shards", {"a": 8, "b": 7, "c": 1}, 2)
assert [shard["duration"] for shard in shards] == [8, 8]
assert run("lcov-summary", "SF:a.py\nDA:1,0\nDA:1,1\nDA:2,0\nend_of_record\n") == {
    "a.py": {"covered": 1, "total": 2}}
before = '<testsuite><testcase classname="Demo" name="works"/></testsuite>'
after = '<testsuite><testcase classname="Demo" name="works"><failure/></testcase></testsuite>'
assert run("junit-summary", after) == {"tests": 1, "error": 0, "pass": 0, "failure": 1, "skipped": 0}
raises("junit-summary", "<not-junit/>")
assert run("junit-delta", before, after)["changed"]["Demo::works"] == {"from": "pass", "to": "failure"}

one = run("reproducible-zip", {"dir/b.txt": "b", "a.txt": "a"})
two = run("reproducible-zip", {"a.txt": "a", "dir/b.txt": "b"})
assert one == two and hashlib.sha256(base64.b64decode(one["base64"])).hexdigest() == one["sha256"]
raises("reproducible-zip", {"file": "a", "file/sub.txt": "b"})
assert run("zip-content-digests", one["base64"])["dir/b.txt"] == {
    "bytes": 1, "sha256": hashlib.sha256(b"b").hexdigest()}
assert run("benchmark-delta", {"a": [1, 2, 3]}, {"a": [2, 3, 4], "new": [1]}) == {
    "benchmarks": {"a": {"before": 2, "after": 3, "change_percent": 50.0, "regressed": True}},
    "added": ["new"], "removed": []}

assert run("env-key-inventory", "# comment\nexport NAME=private\nPORT=2\n") == ["NAME", "PORT"]
assert run("env-key-delta", "TOKEN=before\nOLD=x", "TOKEN=after\nNEW=x") == {
    "changed": ["TOKEN"], "added": ["NEW"], "removed": ["OLD"]}
assert run("redact-fields", {"items": [{"keep": 1, "hide": "x"}]}, ["hide"]) == {
    "items": [{"keep": 1, "hide": "[REDACTED]"}]}
policy = run("http-policy-summary", {"Strict-Transport-Security": "max-age=3600; includeSubDomains",
    "Content-Security-Policy": "default-src 'self';frame-ancestors 'none'", "X-Content-Type-Options": "nosniff"})
assert policy == {"hsts_seconds": 3600, "csp_directives": ["default-src", "frame-ancestors"],
    "blocks_mime_sniffing": True, "frame_policy_declared": True, "referrer_policy_declared": False}
token = run("random-token", 32)
assert len(base64.urlsafe_b64decode(token + "=")) == 32
secret = b"x" * 32
key = base64.b64encode(secret).decode()
tag = run("hmac-sign", "abc", key)
assert tag == hmac.new(secret, b"abc", "sha256").hexdigest()
assert run("hmac-verify", "abc", key, tag) is True
assert run("hmac-verify", "xyz", key, tag) is False
ids = run("pseudonymize-values", ["one", "one", "two"], key, "test")
assert ids[0] == ids[1] != ids[2] and ids[0] != run("pseudonymize-values", ["one"], key, "other")[0]
assert run("log-level-counts", [{"level": " WARN ", "message":"private"}, {"level": "warn"}, {}]) == {
    "warn": 2, "unknown": 1}
assert run("log-time-buckets", [{"timestamp": "2026-12-07T03:20:00+02:00"},
                                {"timestamp": "2026-12-07T01:50:00Z"}]) == {"2026-12-07T01:00:00+00:00": 2}
assert run("scrub-url-query", "https://example.com/a?key=private&x=2", ["key"]) == (
    "https://example.com/a?key=%5BREDACTED%5D&x=2")
assert run("redact-fields", {"Password": "fake", "nested": [{"TOKEN": "fake", "safe": 3}]},
           ["password", "token"]) == {"Password": "[REDACTED]", "nested": [{"TOKEN": "[REDACTED]", "safe": 3}]}
assert run("scrub-url-query", "https://example.com/callback?Token=fake&token=other&keep=1#access_token=fake",
           ["token"]) == "https://example.com/callback?Token=%5BREDACTED%5D&token=%5BREDACTED%5D&keep=1"
assert run("scrub-url-query", "https://example.com/#section", []) == "https://example.com/"
assert run("http-policy-summary", {"Strict-Transport-Security": 'includeSubDomains; Max-Age="31536000"'})[
    "hsts_seconds"] == 31536000
assert run("http-policy-summary", {"Strict-Transport-Security": 'max-age="0"'})["hsts_seconds"] == 0
assert run("http-policy-summary", {"Strict-Transport-Security": 'max-age="42'})["hsts_seconds"] is None

# Simulate a decompression failure at the archive read boundary.
stdout, stderr = io.StringIO(), io.StringIO()
with patch.object(toolbox.zipfile.ZipExtFile, "read", side_effect=zlib.error("invalid compressed input")), \
     redirect_stdout(stdout), redirect_stderr(stderr):
    assert toolbox.main(["zip-content-digests", json.dumps([one["base64"]])]) == 2
assert not stdout.getvalue()
assert "could not process the input" in stderr.getvalue() and "Traceback" not in stderr.getvalue()

assert tested == toolbox.TOOLS.keys() and len(tested) == 50

script = Path(toolbox.__file__)
result = subprocess.run([sys.executable, str(script), "list"], capture_output=True, check=True)
assert {entry["name"] for entry in json.loads(result.stdout)} == tested
result = subprocess.run([sys.executable, str(script), "version-compare", "-"],
                        input=b'["1.2.0","1.3.0"]', capture_output=True, check=True)
assert json.loads(result.stdout) == -1
result = subprocess.run([sys.executable, str(script), "json-canonical", "-"],
                        input=b'["bad input",]', capture_output=True)
assert result.returncode == 2 and b"could not process the input" in result.stderr and not result.stdout
print("PASS: all 50 toolbox operations plus CLI integration")
