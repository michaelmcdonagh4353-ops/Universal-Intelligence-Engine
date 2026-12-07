#!/usr/bin/env python3
"""Render and verify shipped catalogues from registry/tools.json and CLI signatures."""
import argparse
import inspect
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "universal-intelligence-engine"
REGISTRY = ROOT / "registry" / "tools.json"
sys.path.insert(0, str(SKILL / "scripts"))
import uie_tools


def render():
    registry = REGISTRY.read_text(encoding="utf-8")
    entries = json.loads(registry)
    assert [entry["id"] for entry in entries] == list(range(1, 101))
    assert len({entry["name"] for entry in entries}) == 100
    assert {f"{e['id']:03d}" for e in entries if e["status"] == "partial"} == uie_tools.TOOLS.keys()
    assert [e["id"] for e in entries if e["status"] == "implemented"] == [25]
    output = {SKILL / "references" / "tools.json": registry}
    index = [
        "# Numbered operations",
        "",
        "These are the numbered operations, not the main file-analysis commands or the separate 50-command toolbox.",
        "**Partial** is the registry status for a callable, bounded operation, not a claim that the original proposal is complete.",
        "**Implemented** applies to the narrow file signature identifier (025).",
        "Descriptions state the current scope. IDs are unchanged; previous labels are listed on individual pages.",
        "",
        "| ID | Current operation | Status |",
        "| --- | --- | --- |",
    ]
    for entry in entries:
        ident = f"{entry['id']:03d}"
        name, status = entry["name"], entry["status"]
        index.append(f"| {ident} | [{name}](tools/{ident}.md) | {status} |")
        if status == "implemented":
            command = "uie identify FILE"
            call = "Input: a local file. There is no numbered Python wrapper for 025."
        else:
            func = uie_tools.TOOLS[ident]
            assert entry["command"] == f"{func.__module__}.py {ident}"
            command = f"uie run {ident} JSON_ARGUMENT_ARRAY"
            call = f"Positional signature: `{func.__name__}{inspect.signature(func)}`. Values go in a JSON array in this order."
        page = "\n".join([
            f"# {ident} — {name}", "",
            f"**Status:** {status}.", "",
            f"**Scope:** {entry['purpose'].rstrip('.')}.", "",
            f"**CLI:** `{command}`.", "", call, "",
            f"Previous label: {entry['previous_name']}.", "",
        ])
        for root in (ROOT / "docs", SKILL / "references"):
            output[root / "tools" / f"{ident}.md"] = page
    for root in (ROOT / "docs", SKILL / "references"):
        output[root / "CATALOGUE.md"] = "\n".join(index) + "\n"
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Fail on differences without writing files")
    args = parser.parse_args()
    stale = []
    for path, value in render().items():
        if args.check:
            if not path.is_file() or path.read_text(encoding="utf-8") != value:
                stale.append(path.relative_to(ROOT))
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(value, encoding="utf-8", newline="\n")
    if stale:
        parser.exit(1, "Stale catalogue files (run scripts/generate_catalogue.py):\n"
                    + "\n".join(str(path) for path in stale) + "\n")
    print("PASS: catalogue and installed reference agree for all 100 entries")


if __name__ == "__main__":
    main()
