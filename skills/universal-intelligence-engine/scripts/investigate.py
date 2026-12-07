#!/usr/bin/env python3
"""Unified, bounded, read-only local file investigation. No input execution."""
import argparse
import hashlib
import json
import pathlib
import struct
import tempfile
import zipfile

import archive_audit
import binary_report
import source_report
import sections_report

MAX_FILE_SIZE = 1024 * 1024 * 1024

def investigate(path, include_entries=False):
    target=pathlib.Path(path).expanduser().resolve(strict=True)
    if not target.is_file():
        raise ValueError("Expected a regular local file")
    if target.stat().st_size > MAX_FILE_SIZE:
        raise ValueError("File exceeds inspection size limit")
    core=binary_report.inspect_file(str(target))
    analyses={"file":core["analysis"]}
    if target.suffix.lower() == ".py":
        try:
            analyses["python_source"]=source_report.report(str(target))
        except SyntaxError as exc:
            analyses["python_source"]={"available":False,"reason":"Python syntax error",
                                       "line":exc.lineno,"column":exc.offset}
        except ValueError as exc:
            analyses["python_source"]={"available":False,"reason":str(exc)}
    format_name=core["analysis"].get("format","")
    if format_name in ("ELF", "PE") and core["analysis"].get("valid_header"):
        try:
            analyses["sections"]=sections_report.section_report(str(target))["analysis"]
        except (ValueError, OSError) as exc:
            analyses["sections"]={"available":False,"reason":str(exc)[:200]}
    if format_name in ("ZIP","APK","Python wheel"):
        audit=archive_audit.audit_archive(str(target))
        if not include_entries:
            audit={k:v for k,v in audit.items() if k!="entries"}
        analyses["archive_audit"]=audit
    return {
        "schema_version":1,
        "source":core["source"],
        "analyses":analyses,
        "read_only":True,
        "executed_input":False,
        "limitations":[
            "This is static metadata and structural analysis, not runtime debugging",
            "Source code call inference is heuristic",
            "Archive audit does not extract contents or verify member data",
            "Binary inspection is not decompilation or a malware verdict",
        ],
    }

def selftest():
    with tempfile.TemporaryDirectory() as temporary:
        root=pathlib.Path(temporary)
        script=root/"hello.py"
        script.write_text("def hello():\n    return 42\n",encoding="utf-8")
        result=investigate(script)
        assert result["analyses"]["python_source"]["metrics"]["functions"]==1
        assert result["source"]["sha256"]==hashlib.sha256(script.read_bytes()).hexdigest()
        archive=root/"sample.zip"
        with zipfile.ZipFile(archive,"w") as z:
            z.writestr("data.json", '{"ok":true}')
        report=investigate(archive)
        assert report["analyses"]["archive_audit"]["entry_count"]==1
        assert "entries" not in report["analyses"]["archive_audit"]
        assert len(investigate(archive,include_entries=True)["analyses"]["archive_audit"]["entries"])==1
        data=root/"data.bin"
        data.write_bytes(b"\0asm"+(1).to_bytes(4,"little"))
        assert investigate(data)["analyses"]["file"]["format"]=="WebAssembly"
        assert investigate(data)==investigate(data)
        pe=root/"sections.exe"
        raw=bytearray(256)
        raw[:2]=b"MZ"
        struct.pack_into("<I",raw,0x3c,64)
        raw[64:68]=b"PE\0\0"
        struct.pack_into("<HHIIIHH",raw,68,0x8664,1,0,0,0,0,0)
        raw[88:96]=b".text\0\0\0"
        struct.pack_into("<IIII",raw,96,16,0x1000,16,128)
        pe.write_bytes(raw)
        assert investigate(pe)["analyses"]["sections"]["sections"][0]["name"]==".text"

        from unittest.mock import patch
        with patch.object(sections_report, "section_report", wraps=sections_report.section_report) as sections:
            investigate(pe)
            sections.assert_called_once_with(str(pe.resolve()))
        broken=root/"broken.py"
        broken.write_text("def broken(:\n    pass\n",encoding="utf-8")
        partial=investigate(broken)
        assert partial["source"]["filename"] == broken.name and "file" in partial["analyses"]
        assert partial["analyses"]["python_source"]["available"] is False
        assert partial["analyses"]["python_source"]["line"] == 1
    print("PASS: unified investigation for Python, ZIP archives and WebAssembly")

def main():
    parser=argparse.ArgumentParser(description="Read-only file investigation")
    parser.add_argument("path",nargs="?")
    parser.add_argument("--entries",action="store_true",help="Include archive entry details")
    parser.add_argument("--test",action="store_true")
    args=parser.parse_args()
    if args.test:
        selftest()
    elif args.path:
        print(json.dumps(investigate(args.path,args.entries),indent=2,sort_keys=True))
    else:
        parser.error("Provide a file path or --test")

if __name__=="__main__":
    main()
