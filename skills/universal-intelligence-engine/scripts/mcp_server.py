#!/usr/bin/env python3
"""Small MCP stdio server for bounded UIE engineering operations (Python 3.11+)."""
import json
import sys
import os
import sqlite3
import pathlib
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
import sections_report
import project_report
import js_report
import javascript_report
import dependency_inventory
import strings_report
import wasm_sections

MAX_REQUEST_BYTES = 8 * 1024 * 1024
MAX_RESULT_BYTES = 4_000_000

# Backup creation is deliberately not exposed to agents.
# File inspection is scoped to UIE_WORKSPACE, configured by the operator.
DIR_ARGS = {"002", "008", "028", "electron_report", "scan_project", "dependency_inventory", "js_report"}
LIST_FILE_ARGS = {"027":0}
FILE_ARGS = {"001":[0], "003":[0], "005":[0], "015":[0,1], "053":[0],
             "077":[0], "086":[0], "095":[0], "098":[0], "100":[0], "002":[0],
             "008":[0], "023":[0], "024":[0], "028":[0], "085":[0], "075":[0], "004":[0], "021":[0], "022":[0], "026":[0], "binary_report":[0], "archive_audit":[0], "binary_compare":[0,1], "source_report":[0], "investigate":[0], "sections":[0], "electron_report":[0], "scan_project":[0], "dependency_inventory":[0], "js_report":[0], "strings_report":[0], "wasm_sections":[0]}

def check_workspace(ident, arguments):
    if ident not in FILE_ARGS and ident not in LIST_FILE_ARGS:
        return
    workspace = os.environ.get("UIE_WORKSPACE", "").strip()
    if not workspace:
        raise ValueError("File tools require UIE_WORKSPACE to be set")
    root = pathlib.Path(workspace).expanduser().resolve(strict=True)
    if not root.is_dir():
        raise ValueError("UIE_WORKSPACE must be an existing directory")
    if ident in LIST_FILE_ARGS:
        position = LIST_FILE_ARGS[ident]
        if position >= len(arguments) or not isinstance(arguments[position], list) or len(arguments[position]) > 100:
            raise ValueError("Expected list of up to 100 file paths")
        for raw_path in arguments[position]:
            if not isinstance(raw_path, str):
                raise ValueError("File paths must be strings")
            candidate = pathlib.Path(raw_path).expanduser().resolve(strict=True)
            if not candidate.is_relative_to(root) or not candidate.is_file():
                raise ValueError("File outside UIE_WORKSPACE")
        return
    for position in FILE_ARGS[ident]:
        if position >= len(arguments):
            raise ValueError("Missing file or directory argument")
        requested = arguments[position]
        if not isinstance(requested, str):
            raise ValueError("File paths must be strings")
        destination = pathlib.Path(requested).expanduser().resolve(strict=True)
        if not destination.is_relative_to(root):
            raise ValueError("Path outside UIE_WORKSPACE")
        if ident in DIR_ARGS and not destination.is_dir():
            raise ValueError("Expected a directory")
        if ident not in DIR_ARGS and not destination.is_file():
            raise ValueError("Expected a file")

OPERATIONS = {**engineering.TOOLS, **{k:v for k,v in engineering_extra.TOOLS.items() if k != "099"}, **engineering_next.TOOLS, **engineering_four.TOOLS, **engineering_five.TOOLS, **engineering_six.TOOLS, **engineering_seven.TOOLS, "binary_report":binary_report.inspect_file, "archive_audit":archive_audit.audit_archive, "binary_compare":binary_compare.compare_files, "source_report":source_report.report, "investigate":investigate.investigate, "sections":sections_report.section_report, "electron_report":javascript_report.scan, "scan_project":project_report.scan, "dependency_inventory":dependency_inventory.inventory, "js_report":js_report.analyze, "strings_report":strings_report.index_strings, "wasm_sections":wasm_sections.section_report}

def response(request_id, result=None, error=None):
    envelope = {"jsonrpc": "2.0", "id": request_id}
    if error is not None:
        envelope["error"] = error
    else:
        envelope["result"] = result
    sys.stdout.write(json.dumps(envelope, ensure_ascii=True, allow_nan=False) + "\n")
    sys.stdout.flush()

def dispatch(request):
    method = request.get("method")
    request_id = request.get("id")
    if method == "notifications/initialized":
        return
    if method == "initialize":
        response(request_id, {
            "protocolVersion": "2025-03-26",
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": "universal-intelligence-engine", "version": "0.2.0"}
        })
        return
    if method == "ping":
        response(request_id, {})
        return
    if method == "tools/list":
        response(request_id, {"tools": [
            {"name": "uie_" + identifier, "title": function.__name__.replace("_", " ").title(),
             "description": "Bounded local engineering operation " + identifier + ". Consult the skill registry for limitations.",
             "inputSchema": {"type": "object", "properties": {
                 "arguments": {"type": "array", "description": "Positional arguments for this operation"}
             }, "required": ["arguments"], "additionalProperties": False}}
            for identifier,function in sorted(OPERATIONS.items())
        ]})
        return
    if method == "tools/call":
        params = request.get("params", {})
        if not isinstance(params, dict) or not isinstance(params.get("name"), str):
            response(request_id, error={"code":-32602, "message":"Expected tool call parameters with a string name"})
            return
        name = params["name"]
        ident = name.removeprefix("uie_")
        if name != "uie_" + ident or ident not in OPERATIONS:
            response(request_id, {"content": [{"type":"text","text":"Unknown tool"}], "isError":True})
            return
        tool_arguments = params.get("arguments")
        arguments = tool_arguments.get("arguments") if isinstance(tool_arguments, dict) else None
        if not isinstance(arguments, list) or len(arguments) > 12:
            response(request_id, {"content": [{"type":"text","text":"Expected argument array of at most 12 values"}], "isError":True})
            return
        try:
            check_workspace(ident, arguments)
            result = OPERATIONS[ident](*arguments)
            value = json.dumps(result, ensure_ascii=False, allow_nan=False)
            if len(value.encode("utf-8")) > MAX_RESULT_BYTES:
                raise ValueError("Result exceeds 4 MB limit")
            outcome = {"content": [{"type":"text","text":value}], "isError":False}
        except Exception as exc:
            # A tool failure must not terminate the transport or expose a traceback.
            expected = (ValueError, TypeError, OSError, SyntaxError, KeyError, ArithmeticError, sqlite3.Error)
            message = str(exc) if isinstance(exc, expected) else f"Tool failed ({type(exc).__name__})"
            outcome = {"content": [{"type":"text","text":message}], "isError":True}
        response(request_id, outcome)
        return
    if request_id is not None:
        response(request_id, error={"code":-32601, "message":"Method not found"})

def reject_nonfinite(token):
    raise ValueError("Non-finite JSON numbers are not permitted")


def main():
    stream = sys.stdin.buffer
    while line := stream.readline(MAX_REQUEST_BYTES + 1):
        if len(line) > MAX_REQUEST_BYTES:
            while line and not line.endswith(b"\n"):
                line = stream.readline(65536)
            response(None, error={"code":-32600, "message":"Request exceeds 8 MiB limit"})
            continue
        if not line.strip():
            continue
        try:
            request = json.loads(line.decode("utf-8"), parse_constant=reject_nonfinite)
            if not isinstance(request, dict):
                response(None, error={"code":-32600, "message":"Expected JSON object"})
                continue
            dispatch(request)
        except (ValueError, TypeError, RecursionError) as exc:
            response(None, error={"code":-32700, "message":str(exc)})

if __name__ == "__main__":
    main()
