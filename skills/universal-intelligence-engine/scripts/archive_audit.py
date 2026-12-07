#!/usr/bin/env python3
"""Read-only ZIP/APK archive integrity and safety auditing; never extracts or executes."""
import argparse
import hashlib
import json
import pathlib
import re
import stat
import tempfile
import zipfile

MAX_ARCHIVE_BYTES = 1024 * 1024 * 1024
MAX_ENTRIES = 20000
MAX_TOTAL_UNCOMPRESSED = 8 * 1024 * 1024 * 1024
MAX_COMPRESSION_RATIO = 1000

def normalized_entry(name):
    """Return a neutral slash-separated path without changing filesystem state."""
    if not isinstance(name, str) or not name or "\x00" in name:
        raise ValueError("Empty or malformed archive path")
    standard = name.replace("\\\\", "/").replace("\\", "/")
    if standard.startswith("/") or standard.startswith("//"):
        raise ValueError("Absolute archive path")
    if re.match(r"^[a-zA-Z]:", standard):
        raise ValueError("Windows drive archive path")
    segments = standard.split("/")
    if ".." in segments:
        raise ValueError("Parent directory traversal")
    if any(part == "" for part in segments[:-1]):
        raise ValueError("Empty internal archive path segment")
    return "/".join(part for part in segments if part and part != ".")

def audit_archive(path):
    source = pathlib.Path(path).expanduser().resolve(strict=True)
    if not source.is_file() or source.stat().st_size > MAX_ARCHIVE_BYTES:
        raise ValueError("Archive must be a regular file of at most 1 GiB")
    if not zipfile.is_zipfile(source):
        raise ValueError("Expected a ZIP-compatible archive")
    issues = []
    findings = []
    total = 0
    seen = set()
    try:
        container = zipfile.ZipFile(source, "r")
    except (zipfile.BadZipFile, NotImplementedError, UnicodeError) as exc:
        raise ValueError("Invalid or unsupported ZIP metadata") from exc
    with container as archive:
        entries = archive.infolist()
        if len(entries) > MAX_ENTRIES:
            raise ValueError("Archive exceeds entry-count limit")
        for index, entry in enumerate(entries):
            flags = []
            try:
                neutral = normalized_entry(entry.filename)
            except ValueError as exc:
                neutral = None
                flags.append("unsafe-path")
                issues.append({"index": index, "rule": "unsafe-path", "detail": str(exc)})
            if neutral is not None:
                collision_key = neutral.casefold()
                if collision_key in seen:
                    flags.append("duplicate-path")
                    issues.append({"index": index, "rule": "duplicate-path"})
                seen.add(collision_key)
            if entry.flag_bits & 1:
                flags.append("encrypted")
            mode = (entry.external_attr >> 16) & 0xffff
            if stat.S_ISLNK(mode):
                flags.append("symlink")
                issues.append({"index": index, "rule": "symlink"})
            total += entry.file_size
            if total > MAX_TOTAL_UNCOMPRESSED:
                raise ValueError("Archive declares excessive uncompressed size")
            ratio = entry.file_size / max(entry.compress_size, 1)
            if entry.file_size > 1024 * 1024 and ratio > MAX_COMPRESSION_RATIO:
                flags.append("high-compression-ratio")
                issues.append({"index": index, "rule": "high-compression-ratio",
                               "ratio": round(ratio, 1)})
            findings.append({
                "index": index,
                "name": entry.filename,
                "uncompressed_bytes": entry.file_size,
                "compressed_bytes": entry.compress_size,
                "crc32": format(entry.CRC, "08x"),
                "flags": flags,
            })
    digest = hashlib.sha256()
    with source.open("rb") as reader:
        for chunk in iter(lambda: reader.read(1024 * 1024), b""):
            digest.update(chunk)
    return {
        "schema_version": 1,
        "source": {"filename": source.name, "bytes": source.stat().st_size,
                   "sha256": digest.hexdigest()},
        "entry_count": len(findings),
        "declared_uncompressed_bytes": total,
        "issues": issues,
        "needs_review": bool(issues),
        "entries": findings,
        "limitations": [
            "Metadata-only audit: does not decompress file contents or verify data CRC",
            "Flags are indicators, not proof of malicious content",
            "No member is extracted or executed",
        ],
    }

def selftest():
    with tempfile.TemporaryDirectory() as temporary:
        root = pathlib.Path(temporary)
        good = root / "good.zip"
        with zipfile.ZipFile(good, "w") as archive:
            archive.writestr("readme.txt", "hello")
            archive.writestr("folder/notes.txt", "safe")
        report = audit_archive(good)
        assert report["entry_count"] == 2 and not report["needs_review"]
        assert len(report["source"]["sha256"]) == 64
        assert audit_archive(good) == report
        assert normalized_entry("folder/notes.txt") == "folder/notes.txt"
        for entry in ("../secrets.txt", "/etc/passwd", "C:/Windows/system.ini"):
            try:
                normalized_entry(entry)
            except ValueError:
                pass
            else:
                raise AssertionError("Unsafe entry was accepted")
        bad = root / "bad.zip"
        with zipfile.ZipFile(bad, "w") as archive:
            archive.writestr("../escape", "unsafe")
            archive.writestr("A.txt", "a")
            archive.writestr("a.txt", "b")
            link = zipfile.ZipInfo("link")
            link.create_system = 3
            link.external_attr = (stat.S_IFLNK | 0o777) << 16
            archive.writestr(link, "target")
        report = audit_archive(bad)
        labels = {issue["rule"] for issue in report["issues"]}
        assert {"unsafe-path", "duplicate-path", "symlink"} <= labels
        assert report["needs_review"]
        assert all("crc32" in e for e in report["entries"])
        nonzip = root / "x.bin"
        nonzip.write_bytes(b"not a zip")
        try:
            audit_archive(nonzip)
        except ValueError:
            pass
        else:
            raise AssertionError("Non-ZIP input accepted")
    print("PASS: ZIP audit path traversal, duplicate names, symlink, SHA-256 and safe archives")

def main():
    parser = argparse.ArgumentParser(description="Read-only ZIP/APK archive audit")
    parser.add_argument("file", nargs="?")
    parser.add_argument("--test", action="store_true")
    args = parser.parse_args()
    if args.test:
        selftest()
    elif args.file:
        print(json.dumps(audit_archive(args.file), sort_keys=True, indent=2))
    else:
        parser.error("Provide archive path or --test")

if __name__ == "__main__":
    main()
