#!/usr/bin/env python3
"""Read-only JavaScript/TypeScript/Electron import inventory. No code execution."""
import argparse
import hashlib
import json
import pathlib
import re
import tempfile

EXTENSIONS={".js",".cjs",".mjs",".jsx",".ts",".tsx"}
SKIP={"node_modules",".git","dist","build",".next","coverage","target"}
MAX_FILES=500
MAX_MODULE_BYTES=2*1024*1024
IMPORT_PATTERNS=[
    ("import",re.compile(r"\bimport\s+(?:[\w*\s{},]+\s+from\s+)?['\"]([^'\"\r\n]+)['\"]")),
    ("export_from",re.compile(r"\bexport\s+(?:[\w*\s{},]+\s+from\s+)['\"]([^'\"\r\n]+)['\"]")),
    ("require",re.compile(r"\brequire\s*\(\s*['\"]([^'\"\r\n]+)['\"]\s*\)")),
    ("dynamic_import",re.compile(r"\bimport\s*\(\s*['\"]([^'\"\r\n]+)['\"]\s*\)")),
]
def discover(root):
    def walk(folder,depth=0):
        if depth>64:return
        for child in sorted(folder.iterdir(),key=lambda p:p.name):
            if child.is_symlink():continue
            if child.is_dir():
                if child.name not in SKIP:yield from walk(child,depth+1)
            elif child.is_file() and child.suffix.lower() in EXTENSIONS:
                yield child
    yield from walk(root)

def analyze(directory,limit=MAX_FILES):
    root=pathlib.Path(directory).expanduser().resolve(strict=True)
    if not root.is_dir() or type(limit)!=int or not 1<=limit<=MAX_FILES:
        raise ValueError("Expected project directory and valid file limit")
    package=root/"package.json"
    package_data={}
    if package.is_file() and not package.is_symlink():
        if package.stat().st_size>MAX_MODULE_BYTES:
            raise ValueError("package.json too large")
        package_data=json.loads(package.read_text(encoding="utf-8-sig"))
        if not isinstance(package_data,dict):
            raise ValueError("Invalid package manifest")
    dependencies = {}
    for group in ("dependencies", "devDependencies"):
        values = package_data.get(group, {})
        if not isinstance(values, dict):
            raise ValueError(f"Expected package.json {group} to be an object")
        dependencies.update(values)
    modules=[];truncated=False;issues=[]
    for file in discover(root):
        if len(modules)>=limit:
            truncated=True
            break
        path=file.relative_to(root).as_posix()
        if file.stat().st_size>MAX_MODULE_BYTES:
            issues.append({"path":path,"reason":"File exceeds 2 MiB limit"})
            continue
        content=file.read_bytes()
        try:
            source=content.decode("utf-8-sig")
        except UnicodeDecodeError:
            issues.append({"path":path,"reason":"Not UTF-8 text"})
            continue
        found=[]
        for kind,pattern in IMPORT_PATTERNS:
            for match in pattern.finditer(source):
                line=source.count("\n",0,match.start())+1
                found.append({"kind":kind,"specifier":match.group(1),"line":line})
        found.sort(key=lambda x:(x["line"],x["specifier"],x["kind"]))
        modules.append({"path":path,"sha256":hashlib.sha256(content).hexdigest(),
                        "bytes":len(content),"imports":found})
    modules.sort(key=lambda m:m["path"])
    return {
        "schema_version":1,
        "package":{"name":package_data.get("name"),"type":package_data.get("type"),
                   "main":package_data.get("main"),"exports":package_data.get("exports"),
                   "scripts":sorted(package_data.get("scripts",{})) if isinstance(package_data.get("scripts",{}),dict) else []},
        "electron_candidate":bool(package_data.get("main")) and "electron" in dependencies,
        "files_scanned":len(modules),
        "imports_detected":sum(len(module["imports"]) for module in modules),
        "modules":modules,"issues":issues,"truncated":truncated,
        "limitations":[
            "Regex-based static import inventory, not a JavaScript AST",
            "No code execution, source-map resolution, dependency installation or Electron runtime inspection",
            "Dynamic/computed imports, re-exports and aliases may be incomplete",
        ],
    }

def selftest():
    with tempfile.TemporaryDirectory() as directory:
        root=pathlib.Path(directory)
        (root/"package.json").write_text('{"name":"demo","main":"main.js","devDependencies":{"electron":"^35"}}')
        (root/"main.js").write_text('import {join} from "path";\nconst x=require("./local");\n')
        (root/"local.js").write_text('export {foo} from "./other";\nconst task=import("optional");\n')
        (root/"node_modules").mkdir()
        (root/"node_modules"/"ignore.js").write_text("require('hidden')")
        data=analyze(root)
        assert data["files_scanned"]==2 and data["imports_detected"]==4,data
        assert data["electron_candidate"]
        assert not data["truncated"]
        assert analyze(root)==data
        limited=analyze(root,1)
        assert limited["files_scanned"]==1 and limited["truncated"]
        assert {item["specifier"] for module in data["modules"] for item in module["imports"]}=={"path","./local","./other","optional"}
        for group in ("dependencies", "devDependencies"):
            for bad in (None, [], "electron"):
                (root/"package.json").write_text(json.dumps({group: bad}), encoding="utf-8")
                try:
                    analyze(root)
                except ValueError as exc:
                    assert str(exc) == f"Expected package.json {group} to be an object"
                else:
                    raise AssertionError("Invalid dependency group was accepted")
    print("PASS: JavaScript/Electron import inventory and safe project limits")

def main():
    parser=argparse.ArgumentParser(description="Read-only JavaScript/Electron module mapping")
    parser.add_argument("directory",nargs="?")
    parser.add_argument("--test",action="store_true")
    args=parser.parse_args()
    if args.test:selftest()
    elif args.directory:print(json.dumps(analyze(args.directory),indent=2,sort_keys=True))
    else:parser.error("Provide a project directory or --test")
if __name__=="__main__":main()
