#!/usr/bin/env python3
"""Small MCP stdio server for bounded UIE engineering operations (Python 3.11+)."""
import json
import sys
import traceback
import engineering
import engineering_extra
import engineering_next

# Backup creation is deliberately not exposed by default to remote agents.
OPERATIONS = {**engineering.TOOLS, **{k:v for k,v in engineering_extra.TOOLS.items() if k != "099"}, **engineering_next.TOOLS}

def response(request_id, result=None, error=None):
    envelope = {"jsonrpc": "2.0", "id": request_id}
    if error is not None:
        envelope["error"] = error
    else:
        envelope["result"] = result
    sys.stdout.write(json.dumps(envelope, ensure_ascii=False, allow_nan=False) + "\n")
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
        params = request.get("params") or {}
        name = params.get("name", "")
        ident = name.removeprefix("uie_")
        if name != "uie_" + ident or ident not in OPERATIONS:
            response(request_id, {"content": [{"type":"text","text":"Unknown tool"}], "isError":True})
            return
        arguments = (params.get("arguments") or {}).get("arguments")
        if not isinstance(arguments, list) or len(arguments) > 12:
            response(request_id, {"content": [{"type":"text","text":"Expected argument array of at most 12 values"}], "isError":True})
            return
        try:
            result = OPERATIONS[ident](*arguments)
            value = json.dumps(result, ensure_ascii=False, allow_nan=False)
            if len(value) > 4000000:
                raise ValueError("Result exceeds 4 MB limit")
            response(request_id, {"content": [{"type":"text","text":value}], "isError":False})
        except (ValueError, TypeError, OSError, SyntaxError, KeyError, OverflowError, ZeroDivisionError) as exc:
            response(request_id, {"content": [{"type":"text","text":str(exc)}], "isError":True})
        return
    if request_id is not None:
        response(request_id, error={"code":-32601, "message":"Method not found"})

def main():
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            request = json.loads(line)
            if not isinstance(request, dict):
                raise ValueError("Expected JSON object")
            dispatch(request)
        except (json.JSONDecodeError, ValueError, TypeError) as exc:
            response(None, error={"code":-32700,"message":str(exc)})

if __name__ == "__main__":
    main()
