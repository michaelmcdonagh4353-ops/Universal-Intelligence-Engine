#!/usr/bin/env python3
"""Reproducible, bounded file-parser mutation and MCP protocol fuzz checks."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import random
import struct
import subprocess
import sys
import tempfile
import zipfile

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/universal-intelligence-engine/scripts"
sys.path.insert(0, str(SCRIPTS))

import archive_audit
import binary_report
import dependency_inventory
import investigate
import sections_report
import source_report
import wasm_sections


def corpus():
    pe = bytearray(224)
    pe[:2] = b"MZ"
    struct.pack_into("<I", pe, 60, 64)
    pe[64:68] = b"PE\0\0"
    struct.pack_into("<HHIIIHH", pe, 68, 0x8664, 1, 0, 0, 0, 0, 0)
    pe[88:96] = b".text\0\0\0"
    struct.pack_into("<IIII", pe, 96, 8, 4096, 8, 160)

    elf = bytearray(224)
    elf[:6] = b"\x7fELF\x02\x01"
    struct.pack_into("<Q", elf, 40, 64)
    struct.pack_into("<HHH", elf, 58, 64, 2, 1)
    names = b"\0.shstrtab\0"
    elf[192:192 + len(names)] = names
    struct.pack_into("<IIQQQQ", elf, 128, 1, 3, 0, 0, 192, len(names))

    zipped = io.BytesIO()
    with zipfile.ZipFile(zipped, "w") as archive:
        archive.writestr(zipfile.ZipInfo("sample.txt"), "owned test fixture")
    return {
        "sample.exe": (bytes(pe), sections_report.section_report),
        "sample.elf": (bytes(elf), sections_report.section_report),
        "sample.wasm": (b"\0asm\x01\0\0\0\x00\x05\x04name", wasm_sections.section_report),
        "sample.zip": (zipped.getvalue(), archive_audit.audit_archive),
        "sample.py": (b"import math\n\ndef magnitude(x):\n    return math.fabs(x)\n", source_report.report),
        "package.json": (b'{"name":"sample","dependencies":{"sample":"1.0"}}',
                         lambda path: dependency_inventory.inventory(path.parent)),
        "Cargo.toml": (b'[package]\nname="sample"\nversion="0.1.0"\n[dependencies]\nsample="1"\n',
                       lambda path: dependency_inventory.inventory(path.parent)),
    }


def mutations(sample, rng, rounds):
    yield sample
    for end in sorted({0, 1, 4, 8, len(sample) // 2, len(sample) - 1}):
        yield sample[:end]
    for round_index in range(rounds):
        start = rng.randrange(len(sample))
        mode = round_index % 4
        if mode == 0:
            yield sample[:start] + bytes([sample[start] ^ (1 << rng.randrange(8))]) + sample[start + 1:]
        elif mode == 1:
            yield sample[:start] + rng.randbytes(rng.randint(1, 12)) + sample[start:]
        elif mode == 2:
            yield sample[:start] + sample[start + rng.randint(1, 12):]
        else:
            yield sample[:start] + rng.randbytes(rng.randrange(0, 24))


def verify_file_corpus(root, rng, rounds):
    total = 0
    for filename, (sample, parse) in corpus().items():
        subdir = root / filename.replace(".", "-")
        subdir.mkdir()
        path = subdir / filename
        for index, data in enumerate(mutations(sample, rng, rounds)):
            path.write_bytes(data)
            try:
                report = binary_report.inspect_file(path)
                assert report["source"]["size_bytes"] == len(data)
                assert report["source"]["sha256"] == hashlib.sha256(data).hexdigest()
                try:
                    output = parse(path)
                except (ValueError, SyntaxError, zipfile.BadZipFile):
                    if index == 0:
                        raise
                else:
                    assert isinstance(output, dict)
                    json.dumps(output, allow_nan=False)
                if filename.endswith(".py"):
                    partial = investigate.investigate(path)
                    assert partial["read_only"] and not partial["executed_input"]
                    assert partial["source"]["sha256"] == report["source"]["sha256"]
                assert path.read_bytes() == data, "Parser changed its input"
            except Exception as exc:
                raise AssertionError(f"{filename} mutation {index}: {type(exc).__name__}: {exc}") from exc
            total += 1
    return total


def frame(method, request_id, **fields):
    return {"jsonrpc": "2.0", "method": method, "id": request_id, **fields}


def verify_mcp_frames(workspace, rng, rounds):
    payload = []
    expected = []
    count = rounds * 4
    for i in range(count):
        request_id = f"case-{i}"
        mode = i % 8
        if mode == 0:
            raw = b"{" + rng.randbytes(rng.randrange(0, 32)).hex().encode("ascii")
            request_id = None
        elif mode == 1:
            raw = b"\xff" + rng.randbytes(rng.randrange(0, 32)).hex().encode("ascii")
            request_id = None
        else:
            value = rng.choice([None, False, 0, 1.5, [], {}, "plain text", ["value"], {"example": 4}])
            if mode == 2:
                request = frame("tools/call", request_id, params=value)
            elif mode == 3:
                request = frame("tools/call", request_id, params={"name": value})
            elif mode == 4:
                request = frame("tools/call", request_id, params={"name": "uie_006", "arguments": value})
            elif mode == 5:
                request = frame("tools/call", request_id, params={
                    "name": "uie_006", "arguments": {"arguments": [value]}})
            elif mode == 6:
                request = frame("tools/call", request_id, params={
                    "name": "uie_032", "arguments": {"arguments": [value, 0, 2, 3]}})
            else:
                request = frame("unsupported-example-method", request_id)
            raw = json.dumps(request, allow_nan=False).encode("ascii")
        expected.append(request_id)
        payload.append(raw)
        # After each group, check a valid request still works on the same session.
        if i % 8 == 7 or i == count - 1:
            ping_id = f"ping-{i}"
            payload.append(json.dumps(frame("ping", ping_id)).encode("ascii"))
            expected.append(ping_id)

    process = subprocess.run(
        [sys.executable, str(SCRIPTS / "mcp_server.py")],
        input=b"\n".join(payload) + b"\n",
        capture_output=True,
        env=dict(os.environ, UIE_WORKSPACE=str(workspace)),
        timeout=30,
    )
    assert process.returncode == 0, process.stderr.decode("utf-8", errors="replace")
    replies = [json.loads(line) for line in process.stdout.splitlines()]
    assert len(replies) == len(expected), "Lost or unexpected MCP responses"
    for reply, request_id in zip(replies, expected):
        assert reply["jsonrpc"] == "2.0" and reply["id"] == request_id, reply
        assert ("result" in reply) != ("error" in reply), reply
        if request_id is None:
            assert reply["error"]["code"] == -32700, reply
        elif request_id.startswith("ping-"):
            assert reply["result"] == {}, reply
    return len(expected)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=lambda value: int(value, 0), default=0x554945)
    parser.add_argument("--rounds", type=int, default=80, help="Mutations per file fixture")
    args = parser.parse_args()
    if not 1 <= args.rounds <= 4000:
        parser.error("--rounds must be between 1 and 4000")
    print(f"Fuzz seed={args.seed:#x}, rounds={args.rounds}", flush=True)
    rng = random.Random(args.seed)
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        files = verify_file_corpus(root, rng, args.rounds)
        messages = verify_mcp_frames(root, rng, args.rounds)
    print(f"PASS: {files} file cases and {messages} MCP frames")


if __name__ == "__main__":
    main()
