#!/usr/bin/env python3
"""Bounded, read-only comparison of two authorised local binaries."""
import argparse
import hashlib
import json
import pathlib
import tempfile
import binary_report

CHUNK_BYTES = 65536
MAX_COMPARISON_BYTES = 1024 * 1024 * 1024
MAX_RECORDED_DIFFERENCES = 64

def compare_files(first, second):
    left, left_size = binary_report.bounded_file(first)
    right, right_size = binary_report.bounded_file(second)
    if max(left_size, right_size) > MAX_COMPARISON_BYTES:
        raise ValueError("File exceeds the comparison limit")
    differences = []
    changed_chunks = 0
    first_different_byte = None
    common_bytes = min(left_size, right_size)
    with left.open("rb") as a, right.open("rb") as b:
        index = 0
        while True:
            left_chunk, right_chunk = a.read(CHUNK_BYTES), b.read(CHUNK_BYTES)
            if not left_chunk and not right_chunk:
                break
            if left_chunk != right_chunk:
                changed_chunks += 1
                if first_different_byte is None:
                    for offset, (x, y) in enumerate(zip(left_chunk, right_chunk)):
                        if x != y:
                            first_different_byte = index * CHUNK_BYTES + offset
                            break
                    if first_different_byte is None:
                        first_different_byte = index * CHUNK_BYTES + min(len(left_chunk), len(right_chunk))
                if len(differences) < MAX_RECORDED_DIFFERENCES:
                    differences.append({
                        "chunk_index": index,
                        "offset": index * CHUNK_BYTES,
                        "left_length": len(left_chunk),
                        "right_length": len(right_chunk),
                        "left_sha256": hashlib.sha256(left_chunk).hexdigest(),
                        "right_sha256": hashlib.sha256(right_chunk).hexdigest(),
                    })
            index += 1
    left_info = binary_report.inspect_file(left)
    right_info = binary_report.inspect_file(right)
    return {
        "schema_version": 1,
        "left": left_info["source"],
        "right": right_info["source"],
        "identical": left_info["source"]["sha256"] == right_info["source"]["sha256"],
        "first_different_byte": first_different_byte,
        "changed_64k_chunks": changed_chunks,
        "recorded_changed_chunks": differences,
        "format_change": {
            "before": left_info["analysis"].get("format"),
            "after": right_info["analysis"].get("format"),
        },
        "limitations": [
            "Byte-level and format-level comparison only; not semantic code analysis",
            "Changed chunks are recorded without disclosing their raw contents",
            "No input is executed or modified",
        ],
    }

def selftest():
    with tempfile.TemporaryDirectory() as folder:
        root = pathlib.Path(folder)
        left, right, third = root/"left.bin", root/"right.bin", root/"third.bin"
        left.write_bytes(b"alpha" + b"0" * 70000)
        right.write_bytes(b"alpha" + b"0" * 70000)
        third.write_bytes(b"alpha" + b"1" + b"0" * 69999)
        same = compare_files(left, right)
        assert same["identical"] and same["changed_64k_chunks"] == 0
        assert same["first_different_byte"] is None
        different = compare_files(left, third)
        assert not different["identical"] and different["first_different_byte"] == 5
        assert different["changed_64k_chunks"] == 1
        assert different["recorded_changed_chunks"][0]["offset"] == 0
        fourth = root/"fourth.bin"
        fourth.write_bytes(left.read_bytes() + b"x")
        assert compare_files(left, fourth)["first_different_byte"] == left.stat().st_size
        assert compare_files(left, third) == different
    print("PASS: read-only binary comparison, byte offsets, growth and SHA-256")

def main():
    parser=argparse.ArgumentParser(description="Compare authorised local binary files")
    parser.add_argument("first",nargs="?")
    parser.add_argument("second",nargs="?")
    parser.add_argument("--test",action="store_true")
    args=parser.parse_args()
    if args.test:selftest()
    elif args.first and args.second:
        print(json.dumps(compare_files(args.first,args.second),indent=2,sort_keys=True))
    else:parser.error("Expected two file paths or --test")

if __name__=="__main__":
    main()
