#!/usr/bin/env python3
"""Additional bounded local engineering tools (standard library only)."""
import argparse
import ast
import dis
import hashlib
import json
import math
import pathlib
import random
import re
import tempfile
from datetime import datetime

def require_file(path):
    p=pathlib.Path(path).expanduser().resolve(strict=True)
    if not p.is_file():raise ValueError("Expected a regular file")
    return p

def source_discovery(directory):
    root=pathlib.Path(directory).expanduser().resolve(strict=True)
    if not root.is_dir():raise ValueError("Expected directory")
    targets=("README.md","LICENSE","LICENSE.md","Cargo.toml","pyproject.toml","package.json","go.mod","CMakeLists.txt")
    return {"root":str(root),"resources":[{"name":name,"path":str(root/name)}
            for name in targets if (root/name).is_file()]}
    
def technology_fingerprint(directory):
    root=pathlib.Path(directory).expanduser().resolve(strict=True)
    if not root.is_dir():raise ValueError("Expected directory")
    signatures={"Cargo.toml":"Rust/Cargo","pyproject.toml":"Python","package.json":"Node.js",
                "go.mod":"Go","CMakeLists.txt":"CMake","project.godot":"Godot",
                "build.gradle":"Gradle","Package.swift":"Swift Package Manager"}
    return {"technologies":sorted(value for name,value in signatures.items() if (root/name).is_file()),
            "method":"Top-level project manifest detection only"}

def bytecode_explorer(path):
    tree=ast.parse(require_file(path).read_text(encoding="utf-8"))
    program=compile(tree,filename="<inspected>",mode="exec",dont_inherit=True)
    instructions=list(dis.get_instructions(program))
    return {"opcode_counts":dict(sorted(__import__("collections").Counter(i.opname for i in instructions).items())),
            "instruction_count":len(instructions),"scope":"Module-level Python bytecode; no execution"}

def crash_reconstruction(path):
    content=require_file(path).read_text(encoding="utf-8",errors="replace")
    if len(content)>2000000:raise ValueError("Log exceeds size limit")
    lines=content.splitlines()
    exceptions=[{"line":i+1,"text":line.strip()[:240]} for i,line in enumerate(lines)
                if re.search(r"(?:Error|Exception|Traceback|panic|segmentation fault)",line,re.I)]
    return {"matches":exceptions[:100],"match_count":len(exceptions),"scope":"Log markers only, no root cause inference"}

def preservation_manifest(directory):
    root=pathlib.Path(directory).expanduser().resolve(strict=True)
    if not root.is_dir():raise ValueError("Expected directory")
    records=[]
    for p in sorted(root.rglob("*")):
        if p.is_symlink():continue
        if p.is_file():
            if len(records)>=2000:raise ValueError("Too many files")
            h=hashlib.sha256()
            with p.open("rb") as stream:
                for block in iter(lambda:stream.read(65536),b""):h.update(block)
            records.append({"path":p.relative_to(root).as_posix(),"size":p.stat().st_size,"sha256":h.hexdigest()})
    return {"file_count":len(records),"files":records}

def geometry_optimiser(vertices,faces):
    mapping={};unique=[];remap=[]
    if len(vertices)>200000 or len(faces)>400000:raise ValueError("Mesh too large")
    for v in vertices:
        if len(v)!=3:raise ValueError("Expected XYZ vertices")
        key=tuple(float(c) for c in v)
        if not all(math.isfinite(c) for c in key):raise ValueError("Non-finite coordinate")
        if key not in mapping:
            mapping[key]=len(unique);unique.append(list(key))
        remap.append(mapping[key])
    compact=[]
    for face in faces:
        if len(face)<3 or any(type(idx)!=int or idx<0 or idx>=len(vertices) for idx in face):
            raise ValueError("Invalid face")
        compact.append([remap[idx] for idx in face])
    return {"vertices":unique,"faces":compact,"removed_vertices":len(vertices)-len(unique)}

def backend_genesis(service,paths):
    if not re.fullmatch(r"[a-z][a-z0-9_-]{0,39}",service):raise ValueError("Invalid service name")
    if not isinstance(paths,list) or len(paths)>100:raise ValueError("Invalid routes")
    for path in paths:
        if not re.fullmatch(r"/[a-zA-Z0-9_/-]{0,100}",path) or ".." in path:
            raise ValueError("Invalid route")
    return {"name":service,"openapi":"3.0.3","info":{"title":service,"version":"0.1.0"},
            "paths":{path:{"get":{"responses":{"200":{"description":"Successful response"}}}} for path in paths},
            "scope":"OpenAPI contract generation only, no live server"}

def deployment_intelligence(runtime,port):
    if runtime not in ("python","node"):raise ValueError("Unsupported runtime")
    if type(port)!=int or not 1<=port<=65535:raise ValueError("Invalid port")
    if runtime=="python":
        lines=["FROM python:3.12-slim","WORKDIR /app","COPY . /app",f"EXPOSE {port}","CMD [\"python\", \"main.py\"]"]
    else:
        lines=["FROM node:22-slim","WORKDIR /app","COPY . /app",f"EXPOSE {port}","CMD [\"node\", \"index.js\"]"]
    return {"dockerfile":"\n".join(lines)+"\n",
            "scope":"Illustrative container definition; dependencies/security must be reviewed"}

def research_intelligence(sources):
    if not isinstance(sources,list) or len(sources)>1000:raise ValueError("Invalid sources")
    citations={}
    for row in sources:
        url=row.get("url")
        if not isinstance(url,str) or not url.startswith(("https://","http://")):raise ValueError("Invalid source URL")
        citations[url]={"url":url,"title":str(row.get("title",""))[:200]}
    return {"unique_sources":len(citations),"citations":list(citations.values())}

def engineering_reasoning(options,weights):
    if not options or not isinstance(weights,dict):raise ValueError("Invalid decision matrix")
    if any(not isinstance(weight,(float,int)) or weight<0 for weight in weights.values()):
        raise ValueError("Weights must be nonnegative")
    if not sum(weights.values()):raise ValueError("Zero weights")
    scored=[]
    for option in options:
        if not all(k in option.get("metrics",{}) for k in weights):raise ValueError("Missing metric")
        score=sum(float(option["metrics"][k])*weight for k,weight in weights.items())/sum(weights.values())
        scored.append({"name":option["name"],"score":score})
    return {"ranked":sorted(scored,key=lambda x:(-x["score"],x["name"])),
            "assumption":"Larger scores are better; weights and metrics are user-supplied"}

def defensive_code_auditor(path):
    tree=ast.parse(require_file(path).read_text(encoding="utf-8"))
    issues=[]
    for node in ast.walk(tree):
        if isinstance(node,ast.Call):
            name=node.func.id if isinstance(node.func,ast.Name) else (node.func.attr if isinstance(node.func,ast.Attribute) else "")
            if name in ("eval","exec"):
                issues.append({"line":node.lineno,"rule":"dynamic-code-execution"})
            if name in ("run","Popen","call","check_output") and any(kw.arg=="shell" and isinstance(kw.value,ast.Constant) and kw.value.value is True for kw in node.keywords):
                issues.append({"line":node.lineno,"rule":"shell-true"})
    return {"findings":sorted(issues,key=lambda x:(x["line"],x["rule"])),
            "scope":"Limited Python AST heuristics, not a vulnerability assessment"}

def robotics_digital_twin(x,y,heading,left_speed,right_speed,wheel_base,duration):
    if wheel_base<=0 or duration<0:raise ValueError("Invalid wheelbase or duration")
    angular=(right_speed-left_speed)/wheel_base
    linear=(right_speed+left_speed)/2
    if abs(angular)<1e-12:
        return {"x":x+linear*duration*math.cos(heading),"y":y+linear*duration*math.sin(heading),"heading":heading}
    end=heading+angular*duration
    return {"x":x+linear/angular*(math.sin(end)-math.sin(heading)),
            "y":y-linear/angular*(math.cos(end)-math.cos(heading)),"heading":end}

def workflow_compiler(dependencies):
    remaining={str(name):set(items) for name,items in dependencies.items()}
    if any(not items.issubset(remaining) for items in remaining.values()):
        raise ValueError("Unrecognised dependency")
    levels=[]
    while remaining:
        ready=sorted(name for name,items in remaining.items() if not items)
        if not ready:raise ValueError("Dependency cycle")
        levels.append(ready)
        for name in ready:del remaining[name]
        for items in remaining.values():items.difference_update(ready)
    return {"parallel_stages":levels,"task_count":sum(map(len,levels))}

TOOLS={"002":source_discovery,"008":technology_fingerprint,"023":bytecode_explorer,
       "024":crash_reconstruction,"028":preservation_manifest,"049":geometry_optimiser,
       "051":backend_genesis,"060":deployment_intelligence,"078":research_intelligence,
       "079":engineering_reasoning,"085":defensive_code_auditor,
       "093":robotics_digital_twin,"096":workflow_compiler}

def selftest():
    with tempfile.TemporaryDirectory() as tmp:
        root=pathlib.Path(tmp)
        (root/"Cargo.toml").write_text("[package]\nname = 'example'\n")
        assert source_discovery(tmp)["resources"][0]["name"]=="Cargo.toml"
        assert technology_fingerprint(tmp)["technologies"]==["Rust/Cargo"]
        py=root/"module.py"
        py.write_text("value=2\nresult=eval('1+2')\n")
        assert bytecode_explorer(str(py))["instruction_count"]>0
        assert defensive_code_auditor(str(py))["findings"][0]["rule"]=="dynamic-code-execution"
        log=root/"log.txt";log.write_text("Exception: unexpected input\n")
        assert crash_reconstruction(str(log))["match_count"]==1
        assert preservation_manifest(tmp)["file_count"]==3
    mesh=geometry_optimiser([[0,0,0],[0,0,0],[1,0,0],[0,1,0]],[[0,2,3],[1,2,3]])
    assert mesh["removed_vertices"]==1
    assert backend_genesis("demo",["/health"])["paths"]["/health"]["get"]
    assert "FROM python:" in deployment_intelligence("python",8000)["dockerfile"]
    assert research_intelligence([{"url":"https://example.org"},{"url":"https://example.org"}])["unique_sources"]==1
    assert engineering_reasoning([{"name":"A","metrics":{"speed":5}},{"name":"B","metrics":{"speed":2}}],{"speed":1})["ranked"][0]["name"]=="A"
    assert abs(robotics_digital_twin(0,0,0,1,1,1,2)["x"]-2)<1e-9
    assert workflow_compiler({"a":[],"b":["a"],"c":["a"]})["parallel_stages"]==[["a"],["b","c"]]
    print("PASS: 13 additional engineering operations")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("tool",choices=[*TOOLS,"test"])
    p.add_argument("arguments",nargs="?",default="[]")
    a=p.parse_args()
    if a.tool=="test":selftest()
    else:
        values=json.loads(a.arguments)
        if not isinstance(values,list):p.error("Expected JSON argument array")
        print(json.dumps(TOOLS[a.tool](*values),ensure_ascii=False,allow_nan=False))
