#!/usr/bin/env python3
"""Read-only bounded printable-string indexing for local, authorised files."""
import argparse
import json
import pathlib
import re
import tempfile
import hashlib
from itertools import islice, zip_longest

MAX_FILE_BYTES=16*1024*1024
MAX_MATCHES=2000
MAX_TEXT=160
SECRET_MARKERS=re.compile(
    r"(?:password|passwd|api[-_]?key|secret|authorization|access[-_]?token|bearer\s|\btoken\b\s*['\"]?\s*[:=])",
    re.I,
)
TOKEN_SHAPES=re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9_]+|github_pat_[A-Za-z0-9_]+|(?:AKIA|ASIA)[A-Z0-9]{16})\b")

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
    # Share the result budget while both encodings have matches; either encoding
    # can use the remaining slots when the other is exhausted.
    iterators = (pattern.finditer(content) for _, pattern in patterns)
    selected = list(islice(
        ((patterns[index][0], match)
         for pair in zip_longest(*iterators)
         for index, match in enumerate(pair) if match is not None),
        MAX_MATCHES + 1,
    ))
    truncated = len(selected) > MAX_MATCHES
    matches=[]
    for encoding, match in selected[:MAX_MATCHES]:
        raw=match.group()
        text=raw.decode("utf-16le" if encoding=="utf16le" else "ascii")
        redacted=bool(SECRET_MARKERS.search(text) or TOKEN_SHAPES.search(text))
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
        f.write_bytes((b"ordinary ASCII\x00" * (MAX_MATCHES + 5)) +
                      "UTF-16 trailing sample".encode("utf-16le") + b"\x00")
        crowded=index_strings(f)
        assert crowded["truncated"] and crowded["count"]==MAX_MATCHES
        assert any(row["text"]=="UTF-16 trailing sample" and row["encoding"]=="utf16le"
                   for row in crowded["matches"])
        credentials=["token=fictional-value", "ghp_"+("X"*36), "AKIA"+("X"*16),
                     "unlabeled github_pat_"+("X"*30)]
        for encoding in ("ascii", "utf-16le"):
            f.write_bytes(b"\x00\x00".join(value.encode(encoding) for value in credentials))
            hits=index_strings(f)["matches"]
            expected="utf16le" if encoding=="utf-16le" else encoding
            assert sum(hit["encoding"]==expected and hit["redacted"] for hit in hits)==len(credentials)
            assert all(value not in hit["text"] for value in credentials for hit in hits)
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
