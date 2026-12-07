#!/usr/bin/env python3
"""Bounded, read-only local project inventory."""
import argparse
import hashlib
import json
import pathlib
import tempfile
import zipfile
import archive_audit
import binary_report
import source_report

SKIP={".git","node_modules","target",".venv","venv","__pycache__","dist","build"}
MAX_FILE_BYTES=8*1024*1024
MAX_TOTAL_BYTES=128*1024*1024

def scan(directory,limit=500):
    root=pathlib.Path(directory).expanduser().resolve(strict=True)
    if not root.is_dir() or type(limit) is not int or not 1<=limit<=500:
        raise ValueError("Expected directory and integer limit 1..500")
    entries=[]
    skipped=0
    total=0
    def walk(folder,depth=0):
        if depth>64:
            return
        for child in sorted(folder.iterdir(),key=lambda item:item.name):
            if child.is_symlink():
                continue
            if child.is_dir():
                if child.name not in SKIP:
                    yield from walk(child,depth+1)
            elif child.is_file():
                yield child
    for path in walk(root):
        if len(entries)>=limit:
            skipped+=1
            break
        size=path.stat().st_size
        if size>MAX_FILE_BYTES or total+size>MAX_TOTAL_BYTES:
            skipped+=1
            continue
        total+=size
        rel=path.relative_to(root).as_posix()
        item={"path":rel,"bytes":size,"sha256":binary_report.file_digest(path)}
        if path.suffix.lower()==".py":
            try:
                item["python"]=source_report.report(path)["metrics"]
            except (SyntaxError,UnicodeError,ValueError) as exc:
                item["parse_error"]=str(exc)[:150]
        if path.suffix.lower() in (".zip",".apk",".whl"):
            try:
                result=archive_audit.audit_archive(path)
                item["archive"]={"entries":result["entry_count"],
                                 "needs_review":result["needs_review"],
                                 "issues":result["issues"][:20]}
            except (OSError,ValueError,zipfile.BadZipFile) as exc:
                item["archive_error"]=str(exc)[:150]
        entries.append(item)
    return {"file_count":len(entries),"bytes_inspected":total,
            "files":entries,"truncated":skipped>0,
            "inventory_sha256":hashlib.sha256(
                json.dumps(entries,sort_keys=True).encode()).hexdigest(),
            "scope":"Read-only, max 500 files/128 MiB; symlinks and build directories skipped"}

def selftest():
    with tempfile.TemporaryDirectory() as temp:
        root=pathlib.Path(temp)
        (root/"test.py").write_text("def f():\n    return 1\n")
        first=scan(root)
        assert first["file_count"]==1
        assert first["files"][0]["python"]["functions"]==1
        assert scan(root)==first
        with zipfile.ZipFile(root/"assets.zip","w") as archive:
            archive.writestr("safe.txt","ok")
        second=scan(root)
        assert second["file_count"]==2
        safe=next(item for item in second["files"] if item["path"]=="assets.zip")
        assert safe["archive"]["entries"]==1
        assert safe["archive"]["needs_review"] is False
        with zipfile.ZipFile(root/"sample.zip","w") as archive:
            archive.writestr("../escape.txt","unsafe")
        third=scan(root)
        assert third["file_count"]==3
        risky=next(item for item in third["files"] if item["path"]=="sample.zip")
        assert risky["archive"]["needs_review"] is True
        assert risky["archive"]["issues"][0]["rule"]=="unsafe-path"
        ignored=root/"node_modules"
        ignored.mkdir()
        (ignored/"ignored.py").write_text("invalid syntax!!!")
        assert scan(root)==third
        assert scan(root,1)["truncated"]
    print("PASS: bounded project inventory, archive flags, path exclusions and limits")

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("directory",nargs="?")
    parser.add_argument("--test",action="store_true")
    args=parser.parse_args()
    if args.test:
        selftest()
    elif args.directory:
        print(json.dumps(scan(args.directory),indent=2))
    else:
        parser.error("Directory required")
