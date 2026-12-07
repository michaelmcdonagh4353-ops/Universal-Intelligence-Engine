#!/usr/bin/env python3
"""Read-only JavaScript and Electron project structure inventory.
Does not launch Node, npm, Electron or inspected application code.
"""
import argparse
import hashlib
import json
import pathlib
import re
import tempfile

SKIP={"node_modules",".git",".next","dist","build","coverage",".cache"}
EXTENSIONS={".js",".jsx",".mjs",".cjs",".ts",".tsx"}
MAX_FILES=500
MAX_FILE_BYTES=512*1024
MAX_TOTAL_BYTES=20*1024*1024

IMPORT_RE=re.compile(r"""(?:\bimport\s*(?:[\w*$,\s{}]+\s+from\s*)?|\bexport\s+[^;]*?\s+from\s*)['"]([^'"\n]+)['"]|\brequire\s*\(\s*['"]([^'"\n]+)['"]\s*\)|\bimport\s*\(\s*['"]([^'"\n]+)['"]\s*\)""")
IPC_RE=re.compile(r"""\b(?:ipcMain|ipcRenderer)\s*\.\s*(handle|on|send|invoke|sendSync|once)\s*\(\s*['"]([^'"\n]+)['"]""")
SOURCEMAP_RE=re.compile(r"(?m)^[ \t]*//[#@][ \t]*sourceMappingURL=([^\s]+)")
ROUTE_RE=re.compile(r"""(?:app|router)\s*\.\s*(get|post|put|patch|delete|use)\s*\(\s*['"]([^'"\n]+)['"]""")

def scan(directory):
    root=pathlib.Path(directory).expanduser().resolve(strict=True)
    if not root.is_dir():raise ValueError("Expected a directory")
    manifest=root/"package.json"
    package={}
    if not manifest.is_symlink() and manifest.is_file():
        if manifest.stat().st_size>MAX_FILE_BYTES:
            raise ValueError("package.json exceeds limit")
        package=json.loads(manifest.read_text(encoding="utf-8"))
        if not isinstance(package,dict):raise ValueError("Expected package.json object")
    deps={}
    for group in ("dependencies","devDependencies"):
        values=package.get(group,{})
        if not isinstance(values,dict):raise ValueError("Expected dependency objects")
        deps.update(values)
    electron="electron" in deps or "electron" in str(package.get("main","")).lower()
    records=[]
    included=0
    skipped=0
    total=0
    for file in sorted(root.rglob("*")):
        relative=file.relative_to(root)
        if any(part in SKIP for part in relative.parts) or file.is_symlink() or not file.is_file():
            continue
        if file.suffix.lower() not in EXTENSIONS:
            continue
        size=file.stat().st_size
        if size>MAX_FILE_BYTES or included>=MAX_FILES or total+size>MAX_TOTAL_BYTES:
            skipped+=1
            continue
        total+=size
        included+=1
        raw=file.read_bytes()
        try:source=raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            skipped+=1
            included-=1
            continue
        imports=[]
        for match in IMPORT_RE.finditer(source):
            value=next((v for v in match.groups() if v is not None),None)
            if value:imports.append(value)
        ipc=[{"method":method,"channel":channel} for method,channel in IPC_RE.findall(source)]
        routes=[{"method":method.upper(),"path":path} for method,path in ROUTE_RE.findall(source)]
        sourcemaps=SOURCEMAP_RE.findall(source)
        records.append({
            "path":relative.as_posix(),
            "bytes":size,
            "sha256":hashlib.sha256(raw).hexdigest(),
            "imports":sorted(set(imports)),
            "ipc":ipc[:200],
            "routes":routes[:200],
            "source_map_references":sourcemaps[:20],
        })
    main=package.get("main")
    preload_candidates=[r["path"] for r in records if "preload" in pathlib.PurePosixPath(r["path"]).stem.lower()]
    return {
        "schema_version":1,
        "root_name":root.name,
        "project":{"name":package.get("name"),"version":package.get("version"),
                   "entrypoint":main,"electron_dependency":electron,
                   "dependencies":sorted(deps)},
        "source_files":records,
        "source_file_count":included,
        "skipped_source_files":skipped,
        "preload_candidates":preload_candidates,
        "limitations":[
            "Textual static heuristics; not a JavaScript/TypeScript syntax tree",
            "Does not execute scripts, install packages or start Electron",
            "Dynamic IPC routes and computed imports are not discoverable",
            "No files are extracted or modified",
        ]
    }

def selftest():
    with tempfile.TemporaryDirectory() as folder:
        root=pathlib.Path(folder)
        (root/"package.json").write_text(
            '{"name":"demo","version":"1.0","main":"main.js","devDependencies":{"electron":"35.0.0"}}',
            encoding="utf-8")
        (root/"main.js").write_text(
            "import { app } from 'electron';\n"
            "const preload = './preload.js';\n"
            "ipcMain.handle('save-file', function() {});\n"
            "app.get('/health',()=>{});\n"
            "//# sourceMappingURL=main.js.map\n",encoding="utf-8")
        (root/"preload.js").write_text(
            "const { ipcRenderer } = require('electron');\n"
            "ipcRenderer.invoke('save-file');\n",encoding="utf-8")
        ignored=root/"node_modules"
        ignored.mkdir()
        (ignored/"hidden.js").write_text("require('hidden');",encoding="utf-8")
        report=scan(root)
        assert report["source_file_count"]==2
        assert report["project"]["electron_dependency"] is True
        main=next(r for r in report["source_files"] if r["path"]=="main.js")
        assert "electron" in main["imports"]
        assert main["ipc"]==[{"method":"handle","channel":"save-file"}]
        assert main["routes"][0]["path"]=="/health"
        assert main["source_map_references"]==["main.js.map"]
        assert "preload.js" in report["preload_candidates"]
        assert report==scan(root)
        manifest=root/"package.json"
        real_manifest=root/"manifest.json"
        manifest.rename(real_manifest)
        try:
            manifest.symlink_to(real_manifest.name)
        except (NotImplementedError,OSError):
            pass  # Some Windows environments do not permit creating symlinks.
        else:
            assert scan(root)["project"]["name"] is None
            manifest.unlink()
        manifest.write_text('{"dependencies":[]}',encoding="utf-8")
        try:
            scan(root)
        except ValueError:
            pass
        else:
            raise AssertionError("Malformed dependency group should be rejected")
    print("PASS: static Electron JS import, IPC, route and sourcemap inventory")

def main():
    parser=argparse.ArgumentParser(description="Read-only JS/Electron project inventory")
    parser.add_argument("directory",nargs="?")
    parser.add_argument("--test",action="store_true")
    args=parser.parse_args()
    if args.test:selftest()
    elif args.directory:print(json.dumps(scan(args.directory),indent=2,sort_keys=True))
    else:parser.error("Provide directory or --test")

if __name__=="__main__":
    main()
