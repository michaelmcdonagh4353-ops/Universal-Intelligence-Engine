#!/usr/bin/env python3
"""Integration test for the UIE MCP stdio protocol."""
import json
import pathlib
import subprocess
import sys

script = pathlib.Path(__file__).with_name("mcp_server.py")
requests = [
    {"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"uie-tests","version":"1.0"}}},
    {"jsonrpc":"2.0","method":"notifications/initialized","params":{}},
    {"jsonrpc":"2.0","id":2,"method":"tools/list"},
    {"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"uie_032","arguments":{"arguments":[0,0,2,3]}}},
    {"jsonrpc":"2.0","id":4,"method":"tools/call","params":{"name":"uie_999","arguments":{"arguments":[]}}},
    {"jsonrpc":"2.0","id":5,"method":"ping"}
]
result = subprocess.run([sys.executable, str(script)], input="".join(json.dumps(x)+"\n" for x in requests),
                        capture_output=True,text=True,timeout=15)
assert result.returncode == 0, result.stderr
messages = {item["id"]: item for item in map(json.loads, result.stdout.splitlines())}
assert sorted(messages) == [1,2,3,4,5]
assert messages[1]["result"]["serverInfo"]["name"] == "universal-intelligence-engine"
names = {tool["name"] for tool in messages[2]["result"]["tools"]}
assert {"uie_032", "uie_001", "uie_100"} <= names
assert "uie_099" not in names
assert json.loads(messages[3]["result"]["content"][0]["text"])["position"] == 9.0
assert messages[4]["result"]["isError"]
assert messages[5]["result"] == {}
print("PASS: MCP initialize, tool discovery, execution, error and ping")
