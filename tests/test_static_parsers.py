#!/usr/bin/env python3
"""Deterministic malformed-input regression tests for read-only parsers."""
import pathlib
import random
import sys
import tempfile

SCRIPTS=pathlib.Path(__file__).resolve().parents[1]/"skills"/"universal-intelligence-engine"/"scripts"
sys.path.insert(0,str(SCRIPTS))
import binary_report
import sections_report
import wasm_sections
import archive_audit

def test():
    randomizer=random.Random(0xAE710)
    prefixes=[b"",b"MZ",b"\x7fELF",b"\0asm",b"PK\x03\x04",
              bytes.fromhex("cffaedfe"),b"%PDF-"]
    samples=250
    with tempfile.TemporaryDirectory() as temporary:
        path=pathlib.Path(temporary)/"sample.bin"
        for i in range(samples):
            prefix=prefixes[i%len(prefixes)]
            data=prefix+randomizer.randbytes(randomizer.randrange(0,256))
            path.write_bytes(data)
            info=binary_report.inspect_file(path)
            assert info["source"]["size_bytes"]==len(data)
            assert len(info["source"]["sha256"])==64
            for parser in (sections_report.section_report,wasm_sections.section_report):
                try:
                    output=parser(path)
                    assert isinstance(output,dict)
                except (ValueError,OSError,IndexError,KeyError,UnicodeDecodeError):
                    pass
            if data.startswith(b"PK"):
                try:archive_audit.audit_archive(path)
                except (ValueError,OSError):
                    pass
        path.write_bytes(b"\0asm\x01\0\0\0\x01\xff\xff\xff\xff\x0f")
        try:wasm_sections.section_report(path)
        except ValueError:pass
        else:raise AssertionError("Out-of-range section accepted")
    print(f"PASS: {samples} deterministic malformed input fixtures across file parsers")

if __name__=="__main__":
    test()
