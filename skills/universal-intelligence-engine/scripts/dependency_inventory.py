#!/usr/bin/env python3
"""Offline declared-dependency inventory; no package downloads or execution."""
import argparse,hashlib,json,pathlib,tempfile,tomllib
MAX_BYTES=1024*1024
MANIFESTS=("pyproject.toml","Cargo.toml","package.json")
def inventory(directory):
    root=pathlib.Path(directory).expanduser().resolve(strict=True)
    if not root.is_dir():raise ValueError("Expected existing project directory")
    manifests=[];components=[]
    for name in MANIFESTS:
        path=root/name
        if path.is_symlink() or not path.is_file():continue
        if path.stat().st_size>MAX_BYTES:raise ValueError("Manifest too large")
        content=path.read_bytes()
        try:
            record=json.loads(content) if name=="package.json" else tomllib.loads(content.decode("utf-8"))
        except (json.JSONDecodeError,UnicodeError,tomllib.TOMLDecodeError) as exc:
            raise ValueError(f"Invalid {name}") from exc
        if not isinstance(record,dict):raise ValueError(f"Expected an object in {name}")
        manifests.append({"file":name,"sha256":hashlib.sha256(content).hexdigest()})
        if name=="package.json":
            for group in ("dependencies","devDependencies","peerDependencies","optionalDependencies"):
                deps=record.get(group,{})
                if not isinstance(deps,dict):raise ValueError("Invalid npm dependency group")
                for package,spec in sorted(deps.items()):
                    components.append({"ecosystem":"npm","name":package,"requirement":str(spec),"group":group})
        elif name=="Cargo.toml":
            for group in ("dependencies","dev-dependencies","build-dependencies"):
                deps=record.get(group,{})
                if not isinstance(deps,dict):raise ValueError("Invalid Cargo dependency group")
                for package,spec in sorted(deps.items()):
                    if not isinstance(spec,(str,dict)):raise ValueError("Invalid Cargo dependency requirement")
                    components.append({"ecosystem":"cargo","name":package,
                                       "requirement":spec if isinstance(spec,str) else spec.get("version","unspecified"),
                                       "group":group})
        else:
            project=record.get("project",{})
            if not isinstance(project,dict):raise ValueError("Invalid Python project table")
            optional=project.get("optional-dependencies",{})
            if not isinstance(optional,dict):raise ValueError("Invalid Python optional dependencies table")
            for group,deps in [("dependencies",project.get("dependencies",[])),
                               *sorted(optional.items())]:
                if not isinstance(deps,list):raise ValueError("Invalid Python dependency group")
                for spec in deps:
                    components.append({"ecosystem":"python","requirement":str(spec),"group":group})
    return {"schema_version":1,"project_directory":root.name,"manifests":manifests,
            "components":components,"declared_count":len(components),
            "limitations":["Declared dependencies only; no lockfile resolution",
                           "No license, provenance, vulnerability or transitive dependency verification",
                           "No package downloads, installation or network access"]}
def selftest():
    with tempfile.TemporaryDirectory() as tmp:
        root=pathlib.Path(tmp)
        (root/"package.json").write_text('{"name":"sample","dependencies":{"vite":"^6.0.0"}}')
        (root/"Cargo.toml").write_text('[package]\nname="sample"\n[dependencies]\nserde="1"')
        (root/"pyproject.toml").write_text('[project]\nname="sample"\ndependencies=["requests>=2"]')
        result=inventory(root)
        assert result["declared_count"]==3
        assert {c["ecosystem"] for c in result["components"]}=={"npm","cargo","python"}
        assert result==inventory(root)
        assert len(result["manifests"])==3
    print("PASS: offline manifest inventory for npm Cargo Python")
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("directory",nargs="?")
    p.add_argument("--test",action="store_true")
    a=p.parse_args()
    if a.test:selftest()
    elif a.directory:print(json.dumps(inventory(a.directory),indent=2,sort_keys=True))
    else:p.error("Directory required")
