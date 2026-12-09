#!/usr/bin/env python3
"""Unified command interface for the Universal Intelligence Engine Python tools."""
import argparse
import json
import sqlite3
import pathlib
import sys

import engineering
import engineering_extra
import engineering_next
import engineering_four
import engineering_five
import engineering_six
import engineering_seven
import binary_report
import archive_audit
import binary_compare
import source_report
import investigate
import project_report
import js_report
import javascript_report
import sections_report
import dependency_inventory
import strings_report
import wasm_sections

TOOLS = {**engineering.TOOLS, **engineering_extra.TOOLS, **engineering_next.TOOLS, **engineering_four.TOOLS, **engineering_five.TOOLS, **engineering_six.TOOLS, **engineering_seven.TOOLS}
ROOT = pathlib.Path(__file__).resolve().parent.parent
REGISTRY_PATH = ROOT / "references" / "tools.json"

def registry():
    items = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    if len(items) != 100 or len({item["id"] for item in items}) != 100:
        raise ValueError("Invalid capability registry")
    return items

def run(identifier, arguments):
    ident = str(identifier).zfill(3)
    if ident not in TOOLS:
        raise ValueError("Capability not executable: " + ident)
    if not isinstance(arguments, list) or len(arguments) > 12:
        raise ValueError("Expected JSON array of up to 12 positional arguments")
    return TOOLS[ident](*arguments)

def selftest():
    engineering_extra.selftest()
    engineering_next.selftest()
    engineering_four.selftest()
    engineering_five.selftest()
    engineering_six.selftest()
    engineering_seven.selftest()
    binary_report.selftest()
    archive_audit.selftest()
    binary_compare.selftest()
    source_report.selftest()
    investigate.selftest()
    project_report.selftest()
    js_report.selftest()
    javascript_report.selftest()
    sections_report.selftest()
    dependency_inventory.selftest()
    strings_report.selftest()
    wasm_sections.selftest()
    assert engineering.physics(0,0,2,3)["position"] == 9
    assert engineering.stats([1,2,3])["mean"] == 2
    assert len(engineering.terrain(4,5,0.1)) == 5
    assert engineering.order({"b":["a"],"a":[]}) == ["a","b"]
    data = registry()
    registered = {str(item["id"]).zfill(3) for item in data}
    assert set(TOOLS) <= registered
    by_id = {str(item["id"]).zfill(3): item for item in data}
    assert set(TOOLS) == {key for key, item in by_id.items() if item["status"] == "partial"}
    assert all(by_id[key]["command"].endswith(key) for key in TOOLS)
    assert len(TOOLS) == 99
    assert sum(item["status"] == "implemented" for item in data) == 1
    assert sum(item["status"] == "planned" for item in data) == 0
    assert run("032",[0,0,2,3])["position"] == 9
    print("PASS: unified command interface; " + str(len(TOOLS)) + " executable Python operations")

def main():
    parser = argparse.ArgumentParser(description="Universal Intelligence Engine engineering tools")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list", help="List registered tools and implementation statuses")
    commands.add_parser("status", help="Summarise implementation progress")
    deps = commands.add_parser("dependencies", help="Offline dependency manifest inventory")
    deps.add_argument("directory", help="Project directory")
    reporter = commands.add_parser("report", help="Read-only executable/archive metadata report")
    reporter.add_argument("path", help="Local file to inspect")
    auditor = commands.add_parser("audit-archive", help="Read-only ZIP/APK safety report")
    auditor.add_argument("path", help="ZIP or APK file to audit")
    comparator = commands.add_parser("compare", help="Read-only local binary difference report")
    comparator.add_argument("left", help="First file")
    comparator.add_argument("right", help="Second file")
    source = commands.add_parser("source-report", help="Read-only Python call-relationship and AST report")
    source.add_argument("path", help="Python file")
    inquiry = commands.add_parser("investigate", help="Unified read-only file investigation")
    inquiry.add_argument("path", help="Local file")
    jsfile = commands.add_parser("js-report", help="Static JavaScript/TypeScript project import analysis")
    jsfile.add_argument("directory", help="Local JavaScript/TypeScript project directory")
    electron = commands.add_parser("electron-report", help="Static Electron IPC route and source-map inventory")
    electron.add_argument("directory", help="JavaScript/Electron project directory")
    wasm = commands.add_parser("wasm-sections", help="Read-only WebAssembly section metadata")
    wasm.add_argument("path", help="WebAssembly module")
    section = commands.add_parser("sections", help="Read-only PE ELF section metadata")
    section.add_argument("path", help="PE or ELF file")
    strings = commands.add_parser("strings", help="Bounded read-only printable-string index")
    strings.add_argument("path", help="Local file")
    project = commands.add_parser("scan-project", help="Read-only bounded project inventory")
    project.add_argument("directory", help="Local directory to scan")
    runner = commands.add_parser("run", help="Execute one bounded engineering operation")
    runner.add_argument("id", help="Capability ID, such as 032")
    runner.add_argument("arguments", help="JSON array containing operation arguments")
    commands.add_parser("test", help="Run engineering runtime self-tests")
    args = parser.parse_args()
    try:
        if args.command == "list":
            print(json.dumps(registry(), indent=2))
        elif args.command == "status":
            items = registry()
            statuses = {state: sum(item["status"] == state for item in items)
                        for state in ("implemented","partial","planned")}
            print(json.dumps({"registered":len(items),
                              "executable_python_operations":len(TOOLS),
                              "statuses":statuses}, indent=2))
        elif args.command == "js-report":
            print(json.dumps(js_report.analyze(args.directory), indent=2, sort_keys=True))
        elif args.command == "scan-project":
            print(json.dumps(project_report.scan(args.directory), indent=2, sort_keys=True))
        elif args.command == "strings":
            print(json.dumps(strings_report.index_strings(args.path), indent=2, sort_keys=True))
        elif args.command == "electron-report":
            print(json.dumps(javascript_report.scan(args.directory), indent=2, sort_keys=True))
        elif args.command == "wasm-sections":
            print(json.dumps(wasm_sections.section_report(args.path), indent=2, sort_keys=True))
        elif args.command == "sections":
            print(json.dumps(sections_report.section_report(args.path), indent=2, sort_keys=True))
        elif args.command == "investigate":
            print(json.dumps(investigate.investigate(args.path, use_rea=True), indent=2, sort_keys=True))
        elif args.command == "source-report":
            print(json.dumps(source_report.report(args.path), indent=2, sort_keys=True))
        elif args.command == "compare":
            print(json.dumps(binary_compare.compare_files(args.left, args.right), indent=2, sort_keys=True))
        elif args.command == "audit-archive":
            print(json.dumps(archive_audit.audit_archive(args.path), indent=2, sort_keys=True))
        elif args.command == "report":
            print(json.dumps(binary_report.inspect_file(args.path), indent=2, sort_keys=True))
        elif args.command == "dependencies":
            print(json.dumps(dependency_inventory.inventory(args.directory),indent=2,sort_keys=True))
        elif args.command == "run":
            print(json.dumps(run(args.id,json.loads(args.arguments)),
                             indent=2,ensure_ascii=False,allow_nan=False))
        else:
            selftest()
    except (ValueError, TypeError, OSError, SyntaxError, KeyError, OverflowError,
            ZeroDivisionError, sqlite3.Error) as exc:
        print("UIE error: " + str(exc), file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()
