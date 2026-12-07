#!/usr/bin/env python3
"""Read-only bounded printable-string indexing for local, authorised files."""
import argparse
import json
import pathlib
import re
import tempfile
import hashlib

MAX_FILE_BYTES=16*1024*1024
MAX_MATCHES=2000
MAX_TEXT=160
SECRET_MARKERS=re.compile(r"(?:password|passwd|api[-_]?key|secret|authorization|access[-_]?token|bearer\s)",re.I)

def index_strings(path,min_chars=5):
    if type(min_chars)!=int or not 4<=min_chars<=40:
        raise ValueError("Minimum string length must be 4 to 40")
    source=pathlib.Path(path).expanduser().resolve(strict=True)
    if not source.is_file():
        raise ValueError("Expected regular local file")
    if source.stat().st_size>MAX_FILE_BYTES:
        raise ValueError("Maximum input size is 16 MiB")
    content=source.read_bytes()
    patterns=[
        ("ascii",re.compile(rb"[\x20-\x7e]{"+str(min_chars).encode()+rb",}")),
        ("utf16le",re.compile(rb"(?<![\x20-\x7e])(?:[\x20-\x7e]\x00){"+str(min_chars).encode()+rb",}"))
    ]
    matches=[]
    truncated=False
    for encoding,pattern in patterns:
        for match in pattern.finditer(content):
            raw=match.group()
            text=raw.decode("utf-16le" if encoding=="utf16le" else "ascii",errors="replace")
            redacted=bool(SECRET_MARKERS.search(text))
            if len(matches)>=MAX_MATCHES:
                truncated=True
                break
            matches.append({"offset":match.start(),"encoding":encoding,"length":len(text),
                            "text":"[REDACTED: possible credential]" if redacted else text[:MAX_TEXT],
                            "redacted":redacted})
    matches.sort(key=lambda row:(row["offset"],row["encoding"]))
    return {"schema_version":1,"source":{"filename":source.name,
           "bytes":len(content),"sha256":hashlib.sha256(content).hexdigest()},
           "matches":matches,"count":len(matches),"truncated":truncated,
           "limitations":["Printable ASCII and UTF-16LE only; no decompilation",
                          "Possible credentials redacted using simple heuristics, not guaranteed",
                          "Content may still contain private data; review before sharing",
                          "Up to 16 MiB input, 2000 matches, 160 characters per preview"]}

def selftest():
    with tempfile.TemporaryDirectory() as folder:
        f=pathlib.Path(folder)/"app.bin"
        f.write_bytes(b"\x00Hello, World!\x00password=hello123\x00\x00"+
                      "Example path".encode("utf-16le")+b"\x00")
        r=index_strings(f)
        assert any(x["text"]=="Hello, World!" for x in r["matches"])
        assert any(x["redacted"] for x in r["matches"])
        assert any(x["text"]=="Example path" and x["encoding"]=="utf16le" for x in r["matches"])
        assert len(r["source"]["sha256"])==64
        assert index_strings(f)==r
        try:index_strings(f,3)
        except ValueError:pass
        else:raise AssertionError("Invalid lower string bound was accepted")
    print("PASS: ASCII and UTF-16LE strings, source hashes, bounded output and credential redaction")
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("file",nargs="?");p.add_argument("--min-chars",type=int,default=5)
    p.add_argument("--test",action="store_true")
    a=p.parse_args()
    if a.test:selftest()
    elif a.file:print(json.dumps(index_strings(a.file,a.min_chars),indent=2))
    else:p.error("Provide a file or --test")
