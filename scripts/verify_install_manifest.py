#!/usr/bin/env python3
"""Check both skill installers include the Python modules needed by entrypoints."""
import ast
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / "skills/universal-intelligence-engine/scripts"
ENTRIES = ("uie_tools.py", "mcp_server.py", "toolbox.py")

def required_modules():
    available = {p.stem for p in SRC.glob("*.py")}
    required, queue = set(ENTRIES), list(ENTRIES)
    while queue:
        name = queue.pop()
        tree = ast.parse((SRC / name).read_text(encoding="utf-8"))
        for item in ast.walk(tree):
            if isinstance(item, ast.Import):
                imports = [alias.name.partition(".")[0] for alias in item.names]
            elif isinstance(item, ast.ImportFrom):
                imports = [(item.module or "").partition(".")[0]]
            else:
                continue
            for module in imports:
                if module in available:
                    dependency = module + ".py"
                    if dependency not in required:
                        required.add(dependency)
                        queue.append(dependency)
    return sorted(required)

def main():
    filenames = required_modules()
    missing = {}
    for installer in ("install.sh", "install.ps1"):
        content = (ROOT / installer).read_text(encoding="utf-8")
        bundles_all_python = "scripts/*.py" in content or 'scripts/"*.py' in content
        omitted = [] if bundles_all_python else [item for item in filenames if "/scripts/" + item not in content]
        if omitted:
            missing[installer] = omitted
    if missing:
        raise AssertionError("Missing bundled Python dependencies: " + repr(missing))
    print("PASS: both installers bundle all", len(filenames), "required Python modules")

if __name__ == "__main__":
    main()
