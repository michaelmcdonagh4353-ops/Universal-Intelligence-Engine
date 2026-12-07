"""Offline project tooling. All operations are read-only; generated artifacts are returned."""
from __future__ import annotations

import argparse
import base64
import codecs
from collections import Counter, defaultdict
import csv
import difflib
import hashlib
import hmac
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import secrets
import stat
import sys
import tomllib
import unicodedata
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
import xml.etree.ElementTree as ET
import zipfile
import zlib

TOOLS = {}
MAX_INPUT = 2 * 1024 * 1024
MAX_FILE = 32 * 1024 * 1024
MAX_ITEMS = 10_000
HEX256 = re.compile(r"[a-f0-9]{64}")


def tool(func):
    TOOLS[func.__name__.replace("_", "-")] = func
    return func


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sequence(value):
    require(isinstance(value, list) and len(value) <= MAX_ITEMS, "Expected a bounded list")
    return value


def mapping(value):
    require(isinstance(value, dict) and len(value) <= MAX_ITEMS, "Expected a bounded object")
    return value


def dump(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, allow_nan=False, separators=(",", ":"))


def reject_json_constant(_):
    raise ValueError("Non-finite JSON values are unsupported")


def load(text):
    return json.loads(text, parse_constant=reject_json_constant)


def file_path(root, name):
    require(isinstance(name, str) and name, "Expected a relative file path")
    relative = Path(name)
    require(not relative.is_absolute() and not relative.drive and ".." not in relative.parts,
            "Path must be relative to the workspace")
    target = root
    for component in relative.parts:
        target /= component
        info = target.lstat()
        require(not stat.S_ISLNK(info.st_mode)
                and not (getattr(info, "st_file_attributes", 0)
                         & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)),
                "Linked paths are not accepted")
    target = target.resolve(strict=True)
    require(target.is_relative_to(root) and target.is_file(), "Expected a workspace file")
    return target


def file_hash(root, name, algorithms=("sha256",)):
    path = file_path(root, name)
    hashes = {name: hashlib.new(name) for name in algorithms}
    size = 0
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_BINARY", 0) |
                 getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        require(stat.S_ISREG(info.st_mode) and info.st_size <= MAX_FILE, "Unsupported or oversized file")
        for block in iter(lambda: stream.read(65536), b""):
            size += len(block)
            require(size <= MAX_FILE, "File exceeds size limit")
            for digest in hashes.values():
                digest.update(block)
    return {"bytes": size, "digests": {name: digest.hexdigest() for name, digest in hashes.items()}}


@tool
def json_canonical(value):
    """Serialize a value as deterministic compact JSON (not RFC 8785)."""
    return dump(value)


@tool
def json_pointer(value, pointer):
    """Select a value using a JSON Pointer."""
    require(not pointer or pointer.startswith("/"), "Invalid JSON pointer")
    for part in pointer.split("/")[1:]:
        require(not re.search(r"~(?![01])", part), "Invalid JSON pointer escape")
        part = part.replace("~1", "/").replace("~0", "~")
        if isinstance(value, list):
            require(re.fullmatch(r"0|[1-9][0-9]*", part), "Invalid array index")
            value = value[int(part)]
        else:
            value = mapping(value)[part]
    return value


@tool
def json_merge_patch(original, patch):
    """Apply a JSON Merge Patch without mutating inputs."""
    if not isinstance(patch, dict):
        return patch
    result = dict(original) if isinstance(original, dict) else {}
    for key, value in patch.items():
        if value is None:
            result.pop(key, None)
        else:
            result[key] = json_merge_patch(result.get(key), value)
    return result


@tool
def json_to_jsonl(records):
    """Encode an array as newline-delimited JSON."""
    return "".join(dump(row) + "\n" for row in sequence(records))


@tool
def jsonl_to_json(text):
    """Decode newline-delimited JSON into an array."""
    return [load(line) for line in sequence(text.split("\n")) if line.strip()]


def table(text):
    rows = sequence(list(csv.reader(io.StringIO(text, newline=""), strict=True)))
    require(bool(rows) and bool(rows[0]), "CSV requires a header")
    columns, *data = rows
    require(len(set(columns)) == len(columns) and all(columns), "CSV column names must be unique and nonempty")
    require(all(len(row) == len(columns) for row in data), "Every CSV row must match the header")
    return columns, data


def csv_text(columns, data):
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\r\n")
    writer.writerow(columns)
    writer.writerows(data)
    return stream.getvalue()


@tool
def csv_select(text, columns):
    """Extract and reorder named CSV columns."""
    header, rows = table(text)
    require(bool(columns) and len(set(sequence(columns))) == len(columns), "Expected unique columns")
    positions = [header.index(name) for name in columns]
    return csv_text(columns, [[row[i] for i in positions] for row in rows])


@tool
def csv_sort(text, columns, descending=False):
    """Sort CSV rows stably by a list of columns, as text."""
    header, rows = table(text)
    positions = [header.index(name) for name in sequence(columns)]
    return csv_text(header, sorted(rows, key=lambda row: tuple(row[i] for i in positions), reverse=descending))


@tool
def csv_profile(text):
    """Summarize blank cells and distinct values for each CSV column."""
    header, rows = table(text)
    return {"rows": len(rows), "columns": {
        name: {"blank": sum(not row[i].strip() for row in rows),
               "distinct_nonblank": len({row[i] for row in rows if row[i].strip()})}
        for i, name in enumerate(header)}}


@tool
def csv_inner_join(left, right, key):
    """Join CSV tables by a shared column, retaining matching rows."""
    a, rows_a = table(left)
    b, rows_b = table(right)
    ia, ib = a.index(key), b.index(key)
    extra = [i for i in range(len(b)) if i != ib]
    require(not (set(a) & {b[i] for i in extra}), "CSV join output columns would collide")
    index = defaultdict(list)
    for row in rows_b:
        index[row[ib]].append(row)
    result = []
    encoded_budget = 0
    for row in rows_a:
        matches = index.get(row[ia], ())
        require(len(result) + len(matches) <= MAX_ITEMS, "CSV join exceeds row limit")
        for match in matches:
            combined = row + [match[i] for i in extra]
            encoded_budget += sum(2 * len(cell.encode("utf-8")) + 3 for cell in combined)
            require(encoded_budget <= 8 * 1024 * 1024, "CSV join exceeds byte limit")
            result.append(combined)
    return csv_text(a + [b[i] for i in extra], result)


@tool
def toml_to_json(text):
    """Convert TOML into JSON data, formatting dates as ISO strings."""
    return json.loads(json.dumps(tomllib.loads(text), default=lambda value: value.isoformat(), allow_nan=False))


@tool
def multi_digest(root, path, algorithms=None):
    """Compute selected SHA-256, SHA-512 or BLAKE2b digests of a workspace file."""
    algorithms = ["sha256", "sha512", "blake2b"] if algorithms is None else sequence(algorithms)
    require(bool(algorithms) and set(algorithms) <= {"sha256", "sha512", "blake2b"}, "Unsupported digest selection")
    return file_hash(root, path, sorted(set(algorithms)))


def manifest_names(paths):
    names = sequence(paths)
    require(len(names) <= 64 and len(set(names)) == len(names), "Expected up to 64 unique paths")
    return sorted(names)


@tool
def integrity_manifest(root, paths):
    """Build a portable integrity manifest for an explicit file set."""
    files = {}
    total = 0
    for path in manifest_names(paths):
        result = file_hash(root, path)
        total += result["bytes"]
        require(total <= 128 * 1024 * 1024, "File set exceeds byte limit")
        files[path] = {"sha256": result["digests"]["sha256"], "bytes": result["bytes"]}
    return {"version": 1, "files": files}


@tool
def integrity_verify(root, manifest):
    """Verify a manifest, reporting matches, changes and unavailable files."""
    require(mapping(manifest).get("version") == 1, "Unsupported manifest version")
    files = mapping(manifest["files"])
    reports = {}
    total = 0
    for path in manifest_names(list(files)):
        expected = mapping(files[path])
        require(isinstance(expected.get("sha256"), str) and HEX256.fullmatch(expected["sha256"])
                and type(expected.get("bytes")) is int and expected["bytes"] >= 0, "Invalid manifest entry")
        try:
            actual = file_hash(root, path)
        except (OSError, ValueError):
            reports[path] = "unavailable"
            continue
        total += actual["bytes"]
        require(total <= 128 * 1024 * 1024, "File set exceeds byte limit")
        reports[path] = ("match" if hmac.compare_digest(actual["digests"]["sha256"], expected["sha256"])
                         and actual["bytes"] == expected["bytes"] else "changed")
    return {"ok": all(value == "match" for value in reports.values()), "files": reports}


@tool
def duplicate_file_groups(root, paths):
    """Group identical workspace files by size and SHA-256 without deleting anything."""
    groups = defaultdict(list)
    for path, entry in integrity_manifest(root, paths)["files"].items():
        groups[(entry["bytes"], entry["sha256"])].append(path)
    return [{"bytes": size, "sha256": digest, "paths": paths}
            for (size, digest), paths in sorted(groups.items()) if len(paths) > 1]


@tool
def unified_text_diff(before, after, context=3):
    """Produce a unified line diff with a configurable context window."""
    require(type(context) is int and 0 <= context <= 20, "Context must be 0 to 20")
    left, right = before.splitlines(keepends=True), after.splitlines(keepends=True)
    require(len(left) + len(right) <= 4000, "Too many lines to diff")
    diff = difflib.unified_diff(left, right, "before", "after", n=context)
    return "".join(line if line.endswith("\n") else line + "\n\\ No newline at end of file\n"
                   for line in diff)


@tool
def normalize_newlines(text, style="lf"):
    """Convert CR, CRLF and LF to one selected line ending."""
    endings = {"lf": "\n", "crlf": "\r\n", "cr": "\r"}
    require(style in endings, "Unknown line-ending style")
    return re.sub(r"\r\n|\r|\n", lambda _: endings[style], text)


@tool
def inspect_encoding(data_base64):
    """Identify BOM-marked Unicode or strict UTF-8 without guessing legacy encodings."""
    raw = base64.b64decode(data_base64, validate=True)
    for bom, label, decoder in [(codecs.BOM_UTF32_BE, "utf-32-be", "utf-32"),
                                (codecs.BOM_UTF32_LE, "utf-32-le", "utf-32"),
                                (codecs.BOM_UTF16_BE, "utf-16-be", "utf-16"),
                                (codecs.BOM_UTF16_LE, "utf-16-le", "utf-16"),
                                (codecs.BOM_UTF8, "utf-8", "utf-8-sig")]:
        if raw.startswith(bom):
            try:
                raw.decode(decoder)
            except UnicodeError:
                return {"encoding": label, "bom": True, "valid": False}
            return {"encoding": label, "bom": True, "valid": True}
    try:
        raw.decode("utf-8")
    except UnicodeError:
        return {"encoding": "unknown", "bom": False, "valid": False}
    return {"encoding": "utf-8", "bom": False, "valid": True}


@tool
def normalize_unicode(text, form="NFC"):
    """Normalize Unicode to NFC, NFD, NFKC, or NFKD."""
    require(form in {"NFC", "NFD", "NFKC", "NFKD"}, "Unknown Unicode normalization form")
    return unicodedata.normalize(form, text)


@tool
def text_metrics(text):
    """Measure characters, UTF-8 bytes, words, lines and longest line."""
    lines = text.splitlines()
    return {"characters": len(text), "utf8_bytes": len(text.encode("utf-8")), "words": len(text.split()),
            "lines": len(lines), "longest_line": max(map(len, lines), default=0)}


@tool
def repeated_lines(text, minimum=2):
    """Find repeated nonempty lines with occurrence counts."""
    require(type(minimum) is int and minimum >= 2, "Minimum count must be at least two")
    return [{"line": line, "count": count} for line, count in sorted(Counter(text.splitlines()).items())
            if line and count >= minimum]

SEMVER = re.compile(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(?:-([0-9A-Za-z.-]+))?(?:\+([0-9A-Za-z.-]+))?")


def semver(value):
    match = SEMVER.fullmatch(value)
    require(match is not None, "Expected Semantic Versioning 2.0.0")
    major, minor, patch, pre, build = match.groups()
    for segment in (pre, build):
        require(segment is None or all(segment.split(".")), "Empty version identifier")
    ids = pre.split(".") if pre else []
    require(not any(i.isdigit() and len(i) > 1 and i[0] == "0" for i in ids),
            "Numeric prerelease identifiers cannot have leading zeroes")
    return (int(major), int(minor), int(patch)), (
        (1, ()) if not pre else (0, tuple((0, int(i)) if i.isdigit() else (1, i) for i in ids))
    )


@tool
def version_compare(left, right):
    """Compare SemVer precedence, ignoring build metadata."""
    a, b = semver(left), semver(right)
    return (a > b) - (a < b)


@tool
def version_bump(version, level):
    """Bump a major, minor or patch version and drop prerelease/build metadata."""
    core, _ = semver(version)
    index = ("major", "minor", "patch").index(level)
    return ".".join(map(str, (*core[:index], core[index] + 1, *(0,) * (2 - index))))


@tool
def release_notes(subjects):
    """Group Conventional Commit subjects and identify breaking changes."""
    output = defaultdict(list)
    for subject in sequence(subjects):
        match = re.fullmatch(r"([a-z]+)(?:\([^)]+\))?(!)?: (.+)", subject)
        if not match:
            output["other"].append(subject)
        else:
            category, breaking, description = match.groups()
            output["breaking" if breaking else category].append(description)
    return dict(output)


def delta(before, after):
    return {"added": {k: after[k] for k in after.keys() - before.keys()},
            "removed": {k: before[k] for k in before.keys() - after.keys()},
            "changed": {k: {"from": before[k], "to": after[k]}
                        for k in before.keys() & after.keys() if before[k] != after[k]}}


def npm_packages(lock):
    lock = mapping(lock)
    require(lock.get("lockfileVersion") in (2, 3), "Expected npm package-lock v2 or v3")
    return {path: {"version": mapping(entry).get("version"), "integrity": entry.get("integrity"),
                   "link": bool(entry.get("link", False))}
            for path, entry in mapping(lock["packages"]).items() if path}


@tool
def npm_lock_delta(before, after):
    """Compare package-lock v2/v3 package paths, versions, integrity and link flags."""
    return delta(npm_packages(before), npm_packages(after))


def cargo_packages(text):
    document = tomllib.loads(text)
    output = {}
    for package in sequence(document.get("package", [])):
        name = package["name"]
        values = output.setdefault(name, [])
        values.append((package["version"], package.get("source", ""), package.get("checksum", "")))
    return {name: [dict(zip(("version", "source", "checksum"), v)) for v in sorted(versions)]
            for name, versions in output.items()}


@tool
def cargo_lock_delta(before, after):
    """Compare Cargo.lock versions, sources and checksums per package."""
    return delta(cargo_packages(before), cargo_packages(after))


@tool
def npm_declared_delta(before, after):
    """Compare declared npm requirements across four dependency groups."""
    return {group: delta(mapping(before.get(group, {})), mapping(after.get(group, {})))
            for group in ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies")}


def python_groups(text):
    project = mapping(tomllib.loads(text).get("project", {}))
    optional = mapping(project.get("optional-dependencies", {}))
    return {"base": sorted(set(sequence(project.get("dependencies", [])))),
            **{"extra:" + key: sorted(set(sequence(group))) for key, group in optional.items()}}


@tool
def python_requirements_delta(before, after):
    """Compare pyproject.toml base requirements and optional dependency groups."""
    a, b = python_groups(before), python_groups(after)
    return {key: {"added": sorted(set(b.get(key, ())) - set(a.get(key, ()))),
                  "removed": sorted(set(a.get(key, ())) - set(b.get(key, ())))}
            for key in a.keys() | b.keys()}


def components(records):
    result = []
    for component in sequence(records):
        component = mapping(component)
        name, version = component["name"], component["version"]
        require(isinstance(name, str) and name.strip() and isinstance(version, str) and version.strip(),
                "A component requires nonempty name and version strings")
        result.append((name, version))
    require(len(result) == len(set(result)), "Duplicate components")
    return sorted(result)


@tool
def spdx_inventory(name, namespace, created, records):
    """Generate an SPDX 2.3 JSON package inventory from explicitly declared inputs."""
    require(bool(name.strip()) and urlsplit(namespace).scheme in {"https", "http"} and bool(urlsplit(namespace).netloc)
            and "#" not in namespace, "Expected document name and absolute SPDX namespace")
    from datetime import datetime
    datetime.strptime(created, "%Y-%m-%dT%H:%M:%SZ")
    packages = [{"name": title, "versionInfo": version, "SPDXID": f"SPDXRef-Package-{i}",
                 "downloadLocation": "NOASSERTION", "filesAnalyzed": False,
                 "licenseConcluded": "NOASSERTION", "licenseDeclared": "NOASSERTION",
                 "copyrightText": "NOASSERTION"}
                for i, (title, version) in enumerate(components(records), 1)]
    return {"spdxVersion": "SPDX-2.3", "dataLicense": "CC0-1.0", "SPDXID": "SPDXRef-DOCUMENT",
            "name": name, "documentNamespace": namespace,
            "creationInfo": {"created": created, "creators": ["Tool: UIE toolbox"]},
            "packages": packages, "relationships": [
                {"spdxElementId": "SPDXRef-DOCUMENT", "relationshipType": "DESCRIBES",
                 "relatedSpdxElement": p["SPDXID"]} for p in packages]}


@tool
def cyclonedx_inventory(records):
    """Generate a CycloneDX 1.5 JSON component inventory (no inferred licenses or dependencies)."""
    return {"bomFormat": "CycloneDX", "specVersion": "1.5", "version": 1, "components": [
        {"type": "library", "name": name, "version": version, "bom-ref": f"component-{i}"}
        for i, (name, version) in enumerate(components(records), 1)]}


def graph_for(value):
    graph = {name: set(sequence(dependencies)) for name, dependencies in mapping(value).items()}
    require(len(graph) <= 2000 and sum(map(len, graph.values())) <= 20_000, "Graph exceeds limits")
    require(all(deps <= graph.keys() for deps in graph.values()), "Unknown prerequisite")
    return graph


def topo(graph):
    pending = {name: len(deps) for name, deps in graph.items()}
    dependents = defaultdict(list)
    for name, deps in graph.items():
        for dep in deps:
            dependents[dep].append(name)
    layers = []
    ready = sorted(name for name, count in pending.items() if not count)
    while ready:
        layers.append(ready)
        following = []
        for node in ready:
            for child in dependents[node]:
                pending[child] -= 1
                if not pending[child]:
                    following.append(child)
        ready = sorted(following)
    return layers, sorted(name for name, count in pending.items() if count)


@tool
def dependency_cycle(value):
    """Find one concrete dependency cycle, if any, without running project code."""
    graph = graph_for(value)
    _, remaining = topo(graph)
    if not remaining:
        return []
    available = set(remaining)
    node = remaining[0]
    path, first_seen = [], {}
    while node not in first_seen:
        first_seen[node] = len(path)
        path.append(node)
        node = min(graph[node] & available)
    return path[first_seen[node]:] + [node]


@tool
def build_layers(value):
    """Order prerequisite tasks into deterministic parallelizable build layers."""
    layers, left = topo(graph_for(value))
    require(not left, "Build graph contains a cycle")
    return layers


def durations_for(value):
    result = mapping(value)
    require(all(type(seconds) in (int, float) and 0 <= seconds <= 10**9
                for seconds in result.values()), "Expected finite nonnegative durations")
    return result


@tool
def build_critical_path(value, durations):
    """Compute the longest prerequisite chain and its serial duration."""
    graph = graph_for(value)
    duration = durations_for(durations)
    require(graph.keys() == duration.keys(), "Every task needs a duration")
    best = {}
    for node in [name for layer in build_layers(value) for name in layer]:
        time, path = max((best[dep] for dep in graph[node]), default=(0, ()))
        best[node] = (time + duration[node], (*path, node))
    time, path = max(best.values(), default=(0, ()))
    return {"duration": time, "path": list(path)}


@tool
def test_shards(durations, count):
    """Assign longer tests first to the least-loaded deterministic shard."""
    require(type(count) is int and 1 <= count <= 100, "Expected 1 to 100 shards")
    durations = durations_for(durations)
    shards = [{"tests": [], "duration": 0} for _ in range(count)]
    for name, duration in sorted(durations.items(), key=lambda item: (-item[1], item[0])):
        shard = min(shards, key=lambda entry: (entry["duration"], len(entry["tests"])))
        shard["tests"].append(name)
        shard["duration"] += duration
    return shards


@tool
def lcov_summary(text):
    """Count covered and total source lines from LCOV DA records, merging duplicates."""
    files = {}
    current = None
    for line in text.splitlines():
        if line.startswith("SF:"):
            name = line[3:]
            require(bool(name), "Missing LCOV filename")
            current = files.setdefault(name, {})
        elif line.startswith("DA:"):
            require(current is not None, "LCOV line without a source file")
            parts = line[3:].split(",")
            number, count = map(int, parts[:2])
            require(number > 0 and count >= 0, "Invalid LCOV line number or count")
            current[number] = max(current.get(number, 0), count)
        elif line == "end_of_record":
            current = None
    return {name: {"covered": sum(count > 0 for count in lines.values()), "total": len(lines)}
            for name, lines in files.items()}


def junit_cases(text):
    require(not re.search(r"<!\s*(?:DOCTYPE|ENTITY)", text, re.I), "XML declarations with entities are not allowed")
    root = ET.fromstring(text)
    require(root.tag in ("testsuite", "testsuites"), "Expected JUnit suites")
    result = {}
    for case in root.iter("testcase"):
        name = case.get("name")
        require(bool(name), "Missing test case name")
        key = f'{case.get("classname", "")}::{name}'
        require(key not in result, "Duplicate JUnit test identifier")
        result[key] = next((s for s in ("error", "failure", "skipped") if case.find(s) is not None), "pass")
        require(len(result) <= MAX_ITEMS, "JUnit report exceeds test limit")
    return result


@tool
def junit_summary(text):
    """Summarize individual JUnit case outcomes without returning logs."""
    cases = junit_cases(text)
    counts = Counter(cases.values())
    return {"tests": len(cases), **{key: counts[key] for key in ("pass", "failure", "error", "skipped")}}


@tool
def junit_delta(before, after):
    """Report added, removed and changed JUnit case outcomes."""
    return delta(junit_cases(before), junit_cases(after))


def archive_name(name):
    path = PurePosixPath(name)
    reserved = {"CON", "PRN", "AUX", "NUL"} | {p + str(i) for p in ("COM", "LPT") for i in range(1, 10)}
    require(path.as_posix() == name and not path.is_absolute() and bool(path.parts)
            and all(part not in (".", "..") and part[-1] not in ". "
                    and part.split(".")[0].upper() not in reserved for part in path.parts)
            and not re.search(r'[:\\<>"|?*\x00-\x1f]', name),
            "Expected a portable, normalized relative archive path")
    return name

@tool
def reproducible_zip(files):
    """Create an uncompressed, reproducible ZIP from UTF-8 text values and safe relative names."""
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        seen, directories = set(), set()
        for name, content in sorted(mapping(files).items()):
            archive_name(name)
            normalized = unicodedata.normalize("NFC", name).casefold()
            parents = {p.as_posix() for p in PurePosixPath(normalized).parents if p.parts}
            require(normalized not in seen and normalized not in directories and not parents & seen,
                    "Conflicting archive entries")
            seen.add(normalized)
            directories.update(parents)
            entry = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, content.encode("utf-8"))
    data = stream.getvalue()
    return {"base64": base64.b64encode(data).decode("ascii"), "sha256": hashlib.sha256(data).hexdigest()}


@tool
def zip_content_digests(data_base64):
    """Hash bounded ZIP contents in memory without extracting files."""
    with zipfile.ZipFile(io.BytesIO(base64.b64decode(data_base64, validate=True))) as archive:
        entries = [entry for entry in archive.infolist() if not entry.is_dir()]
        require(len(entries) <= 1000 and sum(entry.file_size for entry in entries) <= 8 * 1024 * 1024,
                "Archive exceeds inspection limits")
        result = {}
        for entry in sorted(entries, key=lambda e: e.filename):
            name = archive_name(entry.filename)
            require(name not in result and not entry.flag_bits & 1, "Duplicate or encrypted archive entry")
            with archive.open(entry) as source:
                content = source.read(entry.file_size + 1)
            require(len(content) == entry.file_size, "ZIP size mismatch")
            result[name] = {"bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()}
    return result


@tool
def benchmark_delta(before, after, regression_percent=10):
    """Compare median benchmark durations and flag percentage regressions."""
    import statistics
    require(type(regression_percent) in (int, float) and 0 <= regression_percent <= 1_000_000,
            "Invalid regression threshold")
    result = {}
    for key in before.keys() & after.keys():
        groups = [sequence(group[key]) for group in (before, after)]
        require(all(group and all(type(x) in (int, float) and 0 < x <= 10**12 for x in group)
                    for group in groups), "Expected positive benchmark durations")
        old, new = (statistics.median(group) for group in groups)
        pct = (new - old) / old * 100
        require(abs(pct) < float("inf"), "Duration ratio is out of range")
        result[key] = {"before": old, "after": new, "change_percent": round(pct, 4),
                       "regressed": pct > regression_percent}
    return {"benchmarks": result, "added": sorted(after.keys() - before.keys()),
            "removed": sorted(before.keys() - after.keys())}


def env_entries(text):
    result = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        line = line.removeprefix("export ")
        name, separator, value = line.partition("=")
        name = name.strip()
        require(bool(separator) and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name),
                "Expected single-line NAME=value entries")
        require(name not in result, "Duplicate environment key")
        result[name] = value.strip()
    return result


@tool
def env_key_inventory(text):
    """List dotenv assignment names without printing or expanding their values."""
    return sorted(env_entries(text))


@tool
def env_key_delta(before, after):
    """Compare dotenv variables while never returning their values."""
    a, b = env_entries(before), env_entries(after)
    return {"added": sorted(b.keys() - a.keys()), "removed": sorted(a.keys() - b.keys()),
            "changed": sorted(k for k in a.keys() & b.keys() if a[k] != b[k])}


def folded_names(names):
    names = sequence(names)
    require(all(isinstance(name, str) for name in names), "Expected string names")
    return {name.casefold() for name in names}


@tool
def redact_fields(value, field_names):
    """Replace selected JSON field values at any depth, matching names case-insensitively."""
    fields = folded_names(field_names)

    def visit(node):
        if isinstance(node, dict):
            return {k: "[REDACTED]" if k.casefold() in fields else visit(v) for k, v in node.items()}
        if isinstance(node, list):
            return [visit(item) for item in node]
        return node

    return visit(value)


@tool
def http_policy_summary(headers):
    """Summarize supplied HTTP response security headers without making a network request."""
    h = {name.lower(): value.strip() for name, value in mapping(headers).items()}
    require(len(h) == len(headers), "Duplicate case-insensitive header")
    csp = {part.split()[0].lower() for part in h.get("content-security-policy", "").split(";") if part.split()}
    hsts = re.search(r'(?:^|;)\s*max-age\s*=\s*(?:"([0-9]+)"|([0-9]+))\s*(?:;|$)',
                     h.get("strict-transport-security", ""), re.I)
    return {"hsts_seconds": int(hsts.group(1) or hsts.group(2)) if hsts else None, "csp_directives": sorted(csp),
            "blocks_mime_sniffing": h.get("x-content-type-options", "").lower() == "nosniff",
            "frame_policy_declared": "frame-ancestors" in csp or h.get("x-frame-options", "").upper() in {"DENY", "SAMEORIGIN"},
            "referrer_policy_declared": bool(h.get("referrer-policy"))}


@tool
def random_token(byte_count=32):
    """Generate a URL-safe random token using the OS cryptographic RNG."""
    require(type(byte_count) is int and 16 <= byte_count <= 128, "Token size must be 16 to 128 bytes")
    return secrets.token_urlsafe(byte_count)


def key_bytes(value):
    key = base64.b64decode(value, validate=True)
    require(32 <= len(key) <= 128, "Supply a base64-encoded key of 32 to 128 bytes")
    return key


@tool
def hmac_sign(message, key_base64):
    """Compute an HMAC-SHA256 integrity tag for UTF-8 text; pass keys via stdin, not argv."""
    return hmac.new(key_bytes(key_base64), message.encode("utf-8"), "sha256").hexdigest()


@tool
def hmac_verify(message, key_base64, tag):
    """Verify a lowercase HMAC-SHA256 tag with constant-time comparison."""
    require(isinstance(tag, str) and HEX256.fullmatch(tag), "Invalid HMAC tag")
    return hmac.compare_digest(hmac_sign(message, key_base64), tag)


@tool
def pseudonymize_values(values, key_base64, namespace):
    """Replace each string with a stable, keyed identifier scoped to a namespace."""
    key = key_bytes(key_base64)
    require(isinstance(namespace, str) and bool(namespace.strip()), "Expected a nonempty namespace")
    values = sequence(values)
    require(all(isinstance(value, str) for value in values), "Expected strings")
    return [hmac.new(key, dump([namespace, value]).encode("ascii"), "sha256").hexdigest()
            for value in values]


@tool
def log_level_counts(records):
    """Count levels in structured log records without returning messages."""
    return dict(Counter((mapping(record).get("level") or "unknown").strip().lower() or "unknown"
                        for record in sequence(records)))


@tool
def log_time_buckets(records, bucket_minutes=60):
    """Group timestamped log records into UTC time buckets."""
    from datetime import datetime, timezone
    require(type(bucket_minutes) is int and 1 <= bucket_minutes <= 1440, "Bucket must be 1 to 1440 minutes")
    width = bucket_minutes * 60
    output = Counter()
    for record in sequence(records):
        timestamp = datetime.fromisoformat(mapping(record)["timestamp"])
        require(timestamp.tzinfo is not None, "Timestamps must include an offset")
        boundary = (timestamp.timestamp() // width) * width
        output[datetime.fromtimestamp(boundary, timezone.utc).isoformat()] += 1
    return dict(sorted(output.items()))


@tool
def scrub_url_query(url, keys):
    """Redact query values by case-insensitive key and discard the URL fragment."""
    parts = urlsplit(url)
    require(parts.scheme.lower() in {"http", "https"} and parts.hostname and not parts.username and not parts.password,
            "Expected an HTTP(S) URL without embedded credentials")
    redact = folded_names(keys)
    query = [(k, "[REDACTED]" if k.casefold() in redact else v) for k, v in
             parse_qsl(parts.query, keep_blank_values=True, max_num_fields=1000)]
    return urlunsplit(parts._replace(query=urlencode(query), fragment=""))


FILE_TOOLS = {"multi-digest", "integrity-manifest", "integrity-verify", "duplicate-file-groups"}


def invoke(name, arguments, workspace=None):
    require(name in TOOLS, "Unknown toolbox operation")
    args = sequence(arguments)
    if name in FILE_TOOLS:
        require(workspace is not None, "File tools require a workspace")
        root = Path(workspace).expanduser().resolve(strict=True)
        require(root.is_dir(), "Workspace must be an existing directory")
        return TOOLS[name](root, *args)
    return TOOLS[name](*args)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tool", choices=["list", *sorted(TOOLS)])
    parser.add_argument("arguments", nargs="?", help="JSON argument array; '-' reads it from stdin")
    parser.add_argument("--workspace", default=".", help="Root for file operations (defaults to current directory)")
    args = parser.parse_args(argv)
    try:
        if args.tool == "list":
            result = [{"name": name, "description": func.__doc__} for name, func in sorted(TOOLS.items())]
        else:
            if args.arguments in (None, "-"):
                raw = sys.stdin.buffer.read(MAX_INPUT + 1)
            else:
                raw = args.arguments.encode("utf-8")
            require(len(raw) <= MAX_INPUT, "Input exceeds 2 MiB")
            result = invoke(args.tool, load(raw.decode("utf-8")), args.workspace)
        output = dump(result)
        require(len(output) <= 8 * 1024 * 1024, "Result exceeds 8 MiB")
        print(output)
        return 0
    except (ValueError, TypeError, AttributeError, IndexError, KeyError, OSError, OverflowError,
            RecursionError, csv.Error, ET.ParseError, zipfile.BadZipFile, zlib.error, NotImplementedError):
        print(f"UIE toolbox: {args.tool} could not process the input; check its argument types, format, and limits.",
              file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
