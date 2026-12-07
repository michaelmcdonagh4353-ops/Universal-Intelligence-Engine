#!/usr/bin/env python3
"""Bounded, stdlib-only engineering operations. All inputs are explicit and local."""
import argparse
import ast
import collections
import csv
import hashlib
import json
import pathlib
import re
import shutil
import sqlite3
import struct
import tempfile
import tomllib

def existing_file(value):
    p = pathlib.Path(value).expanduser().resolve(strict=True)
    if not p.is_file():
        raise ValueError("Expected a regular file")
    return p

def product_resolver(path):
    p = existing_file(path)
    h = hashlib.sha256()
    with p.open("rb") as stream:
        for block in iter(lambda: stream.read(65536), b""):
            h.update(block)
    return {"name": p.name, "extension": p.suffix.lower(), "bytes": p.stat().st_size, "sha256": h.hexdigest()}

def architecture_atlas(path):
    tree = ast.parse(existing_file(path).read_text(encoding="utf-8"))
    imports = sorted({alias.name.split(".")[0] for node in ast.walk(tree)
                      if isinstance(node, ast.Import) for alias in node.names} |
                     {node.module.split(".")[0] for node in ast.walk(tree)
                      if isinstance(node, ast.ImportFrom) and node.module})
    return {"imports": imports, "classes": sorted(node.name for node in tree.body if isinstance(node, ast.ClassDef)),
            "functions": sorted(node.name for node in tree.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)))}

def dependency_genome(path):
    """Inventory declared first-party dependencies, without resolving or installing."""
    manifest = existing_file(path)
    if manifest.name == "package.json":
        document = json.loads(manifest.read_text(encoding="utf-8"))
        if not isinstance(document, dict):
            raise ValueError("package.json must contain an object")
        sections = ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies")
        dependencies = []
        for section in sections:
            entries = document.get(section, {})
            if not isinstance(entries, dict):
                raise ValueError("Invalid dependency section: " + section)
            dependencies.extend({"name":name, "requirement":spec, "group":section}
                                for name,spec in sorted(entries.items()))
        return {"ecosystem":"npm", "project":document.get("name"), "dependencies":dependencies,
                "declared_count":len(dependencies), "resolved":False}
    document = tomllib.loads(manifest.read_text(encoding="utf-8"))
    if manifest.name == "Cargo.toml":
        package = document.get("package", {})
        dependencies = []
        for section in ("dependencies", "dev-dependencies", "build-dependencies"):
            entries = document.get(section, {})
            if not isinstance(entries, dict):
                raise ValueError("Invalid dependency section: " + section)
            for name,spec in sorted(entries.items()):
                dependencies.append({"name":name, "requirement":spec, "group":section})
        return {"ecosystem":"cargo", "project":package.get("name"),
                "dependencies":dependencies, "declared_count":len(dependencies),
                "resolved":False, "note":"Target-specific and workspace-inherited dependencies are not expanded."}
    if manifest.name == "pyproject.toml":
        project = document.get("project", {})
        dependencies = [{"requirement":item,"group":"dependencies"} for item in project.get("dependencies", [])]
        for group,entries in sorted(project.get("optional-dependencies",{}).items()):
            dependencies.extend({"requirement":item,"group":group} for item in entries)
        return {"ecosystem":"python", "project":project.get("name"),
                "dependencies":dependencies, "declared_count":len(dependencies),
                "requires_python":project.get("requires-python"), "resolved":False}
    raise ValueError("Supported dependency manifests: pyproject.toml, Cargo.toml, package.json")

def evidence_graph(edges, start):
    graph = collections.defaultdict(set)
    for a, b in edges:
        graph[str(a)].add(str(b))
    seen = {str(start)}
    queue = collections.deque([str(start)])
    while queue:
        for dest in sorted(graph[queue.popleft()]):
            if dest not in seen:
                seen.add(dest)
                queue.append(dest)
    return {"reachable": sorted(seen)}

def visual_comparison(first, second):
    def read_ppm(path):
        content = existing_file(path).read_text(encoding="ascii").split()
        if len(content) < 4 or content[0] != "P3":
            raise ValueError("Only ASCII P3 PPM files are supported")
        width, height, maxval = map(int, content[1:4])
        if not (1 <= width * height <= 1000000 and 1 <= maxval <= 65535):
            raise ValueError("Invalid PPM header")
        pixels = list(map(int, content[4:]))
        if len(pixels) != width * height * 3 or any(v < 0 or v > maxval for v in pixels):
            raise ValueError("Invalid PPM pixels")
        return width, height, [v / maxval for v in pixels]
    w1, h1, a = read_ppm(first)
    w2, h2, b = read_ppm(second)
    if (w1, h1) != (w2, h2):
        raise ValueError("Image dimensions differ")
    return {"width": w1, "height": h1,
            "mean_squared_error": sum((x-y)**2 for x,y in zip(a,b))/len(a)}

def data_layout(format_spec):
    if not re.fullmatch(r"[<>=!]?(?:[1-9][0-9]{0,3})?[xcbB?hHiIlLqQnNefdspP]+", format_spec):
        raise ValueError("Unsupported format specification")
    size = struct.calcsize(format_spec)
    if size > 1048576:
        raise ValueError("Layout is too large")
    return {"format": format_spec, "bytes": size}

def world_architect(width, height, seed):
    if not (1 <= width <= 256 and 1 <= height <= 256):
        raise ValueError("World dimensions must be 1–256")
    seed = int(seed)
    def cell(x, y):
        value = ((x * 73856093) ^ (y * 19349663) ^ seed) & 0xffffffff
        value ^= value >> 16
        value = (value * 0x7feb352d) & 0xffffffff
        return "water" if value % 13 < 2 else ("forest" if value % 13 < 6 else "plain")
    return {"width": width, "height": height,
            "tiles": [[cell(x,y) for x in range(width)] for y in range(height)]}

def database_intelligence(path):
    p = existing_file(path)
    uri = "file:" + str(p).replace("?", "%3F").replace("#", "%23") + "?mode=ro"
    con = sqlite3.connect(uri, uri=True)
    try:
        rows = con.execute("SELECT name, type, sql FROM sqlite_master WHERE type IN ('table','view') ORDER BY name").fetchall()
        return [{"name": name, "type": typ, "definition": sql} for name,typ,sql in rows if not name.startswith("sqlite_")]
    finally:
        con.close()

def semantic_code(path):
    tree = ast.parse(existing_file(path).read_text(encoding="utf-8"))
    symbols = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            symbols.append({"name": node.name, "line": node.lineno,
                            "kind": "class" if isinstance(node, ast.ClassDef) else "function"})
    return sorted(symbols, key=lambda item: (item["line"], item["name"]))

def supply_chain(path):
    entries = []
    for line in existing_file(path).read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith("#"):
            entries.append(stripped)
    return {"declared_requirements": entries, "count": len(entries),
            "note": "Manifest inventory only; does not assess vulnerabilities."}

def data_intelligence(path, column):
    with existing_file(path).open(newline="", encoding="utf-8-sig") as stream:
        rows = csv.DictReader(stream)
        if column not in (rows.fieldnames or []):
            raise ValueError("Column not found")
        values = [float(row[column]) for row in rows if row[column].strip()]
    if not values:
        raise ValueError("No numeric values")
    return {"column": column, "count": len(values), "min": min(values),
            "max": max(values), "mean": sum(values)/len(values)}

def documentation_genesis(path):
    tree = ast.parse(existing_file(path).read_text(encoding="utf-8"))
    return {"module_docstring": ast.get_docstring(tree),
            "entries": [{"name": node.name, "docstring": ast.get_docstring(node)}
                        for node in tree.body if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))]}

def recovery_checkpoint(source, destination):
    src = existing_file(source)
    target = pathlib.Path(destination).expanduser().resolve()
    if src == target:
        raise ValueError("Destination must differ from source")
    if target.exists():
        raise FileExistsError("Refusing to overwrite existing backup")
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, target)
    return {"backup": str(target), "sha256": product_resolver(str(target))["sha256"]}

def plugin_validator(path):
    manifest = json.loads(existing_file(path).read_text(encoding="utf-8"))
    if not isinstance(manifest, dict):
        raise ValueError("Manifest must be a JSON object")
    required = ("name", "version", "entrypoint")
    missing = [key for key in required if not isinstance(manifest.get(key), str) or not manifest[key].strip()]
    return {"valid": not missing, "missing_fields": missing}

TOOLS = {
    "001": product_resolver, "003": architecture_atlas, "005": dependency_genome,
    "010": evidence_graph, "015": visual_comparison, "030": data_layout,
    "033": world_architect, "053": database_intelligence, "077": semantic_code,
    "086": supply_chain, "095": data_intelligence, "098": documentation_genesis,
    "099": recovery_checkpoint, "100": plugin_validator
}

def selftest():
    with tempfile.TemporaryDirectory() as folder:
        base = pathlib.Path(folder)
        source = base / "module.py"
        source.write_text('"""Module."""\nimport os\nclass Example:\n    """A class."""\n    def run(self):\n        return 1\n')
        assert len(product_resolver(str(source))["sha256"]) == 64
        assert architecture_atlas(str(source))["imports"] == ["os"]
        assert semantic_code(str(source))[0]["name"] == "Example"
        assert documentation_genesis(str(source))["module_docstring"] == "Module."
        deps = base / "pyproject.toml"
        deps.write_text('[project]\ndependencies = ["numpy>=1"]\n')
        assert dependency_genome(str(deps))["dependencies"][0]["requirement"] == "numpy>=1"
        cargo = base / "Cargo.toml"
        cargo.write_text('[package]\\nname = "demo"\\n[dependencies]\\nserde = "1"\\n')
        assert dependency_genome(str(cargo))["dependencies"][0]["name"] == "serde"
        npm = base / "package.json"
        npm.write_text('{"name":"demo","dependencies":{"vite":"^6"}}')
        assert dependency_genome(str(npm))["dependencies"][0]["name"] == "vite"
        assert evidence_graph([["a","b"],["b","c"]], "a")["reachable"] == ["a","b","c"]
        pic = base / "picture.ppm"
        pic.write_text("P3\n1 1\n255\n255 0 0\n")
        assert visual_comparison(str(pic), str(pic))["mean_squared_error"] == 0
        assert data_layout("<Ih")["bytes"] == 6
        assert world_architect(2,2,5) == world_architect(2,2,5)
        db = base / "test.db"
        con = sqlite3.connect(db)
        con.execute("CREATE TABLE examples (id INTEGER)")
        con.commit()
        con.close()
        assert database_intelligence(str(db))[0]["name"] == "examples"
        requirements = base / "requirements.txt"
        requirements.write_text("pytest==8.0\n")
        assert supply_chain(str(requirements))["count"] == 1
        dataset = base / "data.csv"
        dataset.write_text("value\n2\n4\n")
        assert data_intelligence(str(dataset), "value")["mean"] == 3
        checkpoint = base / "copy.py"
        assert recovery_checkpoint(str(source), str(checkpoint))["sha256"] == product_resolver(str(source))["sha256"]
        manifest = base / "plugin.json"
        manifest.write_text('{"name":"x","version":"1.0","entrypoint":"run"}')
        assert plugin_validator(str(manifest))["valid"]
    print("PASS: 14 bounded engineering operations")

def main():
    parser = argparse.ArgumentParser(description="Universal Intelligence Engine additional tools")
    parser.add_argument("tool", choices=[*TOOLS, "test"])
    parser.add_argument("arguments", nargs="?", default="[]", help="JSON array of arguments")
    args = parser.parse_args()
    if args.tool == "test":
        selftest()
    else:
        parameters = json.loads(args.arguments)
        if not isinstance(parameters, list):
            parser.error("Arguments must be a JSON array")
        print(json.dumps(TOOLS[args.tool](*parameters), indent=2))

if __name__ == "__main__":
    main()
