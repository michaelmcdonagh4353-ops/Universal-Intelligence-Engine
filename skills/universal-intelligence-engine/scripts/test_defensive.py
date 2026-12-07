#!/usr/bin/env python3
"""Deterministic malformed-input regression coverage for read-only analysis."""
import os
import pathlib
import random
import tempfile
import zipfile
import binary_report
import archive_audit
import binary_compare
import source_report
import investigate
import project_report

def selftest():
    rng=random.Random(73413)
    with tempfile.TemporaryDirectory() as tmp:
        root=pathlib.Path(tmp)
        for n in range(160):
            path=root/("sample_%03d.bin"%n)
            payload=rng.randbytes(n%103)
            path.write_bytes(payload)
            report=binary_report.inspect_file(path)
            assert report["source"]["size_bytes"]==len(payload)
            assert len(report["source"]["sha256"])==64
            assert investigate.investigate(path)["read_only"]
        script=root/"input.py"
        script.write_text("def go():\n    return 2\n",encoding="utf-8")
        assert source_report.report(script)["metrics"]["functions"]==1
        same=binary_compare.compare_files(script,script)
        assert same["identical"] and same["first_different_byte"] is None
        archive=root/"safe.zip"
        with zipfile.ZipFile(archive,"w") as z:z.writestr("safe.txt","ok")
        assert not archive_audit.audit_archive(archive)["needs_review"]
        assert project_report.scan(root,500)["file_count"]==162
    print("PASS: 160 deterministic malformed binary samples and integration checks")

if __name__=="__main__":
    selftest()
