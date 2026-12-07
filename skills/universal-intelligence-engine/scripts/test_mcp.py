#!/usr/bin/env python3
"""Integration test for the UIE MCP stdio protocol."""
import json
import pathlib
import subprocess
import sys
import os
import tempfile
import zipfile

script = pathlib.Path(__file__).with_name("mcp_server.py")
requests = [
    {"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"uie-tests","version":"1.0"}}},
    {"jsonrpc":"2.0","method":"notifications/initialized","params":{}},
    {"jsonrpc":"2.0","id":2,"method":"tools/list"},
    {"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"uie_032","arguments":{"arguments":[0,0,2,3]}}},
    {"jsonrpc":"2.0","id":4,"method":"tools/call","params":{"name":"uie_999","arguments":{"arguments":[]}}},
    {"jsonrpc":"2.0","id":5,"method":"ping"},
    {"jsonrpc":"2.0","id":6,"method":"tools/call","params":{"name":"uie_001","arguments":{"arguments":[str(script)]}}}
]
result = subprocess.run([sys.executable, str(script)], input="".join(json.dumps(x)+"\n" for x in requests),
                        capture_output=True,text=True,timeout=15)
assert result.returncode == 0, result.stderr
messages = {item["id"]: item for item in map(json.loads, result.stdout.splitlines())}
assert sorted(messages) == [1,2,3,4,5,6]
assert messages[1]["result"]["serverInfo"]["name"] == "universal-intelligence-engine"
names = {tool["name"] for tool in messages[2]["result"]["tools"]}
assert {"uie_032", "uie_001", "uie_100", "uie_binary_report"} <= names
assert "uie_099" not in names
assert json.loads(messages[3]["result"]["content"][0]["text"])["position"] == 9.0
assert messages[4]["result"]["isError"]
assert messages[5]["result"] == {}
assert messages[6]["result"]["isError"]
assert "UIE_WORKSPACE" in messages[6]["result"]["content"][0]["text"]
workspace_env = os.environ.copy()
workspace_env["UIE_WORKSPACE"] = str(script.parent)
scoped_request = {"jsonrpc":"2.0","id":7,"method":"tools/call","params":{"name":"uie_001","arguments":{"arguments":[str(script)]}}}
scoped = subprocess.run([sys.executable,str(script)],input=json.dumps(scoped_request)+"\n",capture_output=True,text=True,timeout=15,env=workspace_env)
assert scoped.returncode == 0, scoped.stderr
scoped_result = json.loads(scoped.stdout)["result"]
assert not scoped_result["isError"]
assert json.loads(scoped_result["content"][0]["text"])["name"] == script.name
with tempfile.TemporaryDirectory() as tmp:
    workspace_env["UIE_WORKSPACE"] = tmp
    denied = subprocess.run([sys.executable,str(script)],input=json.dumps(scoped_request)+"\n",capture_output=True,text=True,timeout=15,env=workspace_env)
    assert json.loads(denied.stdout)["result"]["isError"]
report_request = {"jsonrpc":"2.0","id":8,"method":"tools/call",
                  "params":{"name":"uie_binary_report","arguments":{"arguments":[str(script)]}}}
workspace_env["UIE_WORKSPACE"] = str(script.parent)
allowed = subprocess.run([sys.executable,str(script)],input=json.dumps(report_request)+"\n",
                         capture_output=True,text=True,timeout=15,env=workspace_env)
assert allowed.returncode == 0, allowed.stderr
allowed_report = json.loads(allowed.stdout)["result"]
assert not allowed_report["isError"]
report = json.loads(allowed_report["content"][0]["text"])
assert report["source"]["filename"] == script.name
assert report["source"]["sha256"]
with tempfile.TemporaryDirectory() as tmp:
    workspace_env["UIE_WORKSPACE"] = tmp
    blocked = subprocess.run([sys.executable,str(script)],input=json.dumps(report_request)+"\n",
                             capture_output=True,text=True,timeout=15,env=workspace_env)
    assert blocked.returncode == 0
    assert json.loads(blocked.stdout)["result"]["isError"]
with tempfile.TemporaryDirectory() as tmp:
    archive_path = pathlib.Path(tmp) / "safe.zip"
    with zipfile.ZipFile(archive_path, "w") as archive:
        archive.writestr("safe.txt", "test")
    workspace_env["UIE_WORKSPACE"] = tmp
    archive_request = {"jsonrpc": "2.0", "id": 9, "method": "tools/call",
                       "params": {"name": "uie_archive_audit",
                                  "arguments": {"arguments": [str(archive_path)]}}}
    allowed_archive = subprocess.run([sys.executable, str(script)],
                                    input=json.dumps(archive_request)+"\n",
                                    capture_output=True, text=True, timeout=15, env=workspace_env)
    assert allowed_archive.returncode == 0, allowed_archive.stderr
    result = json.loads(allowed_archive.stdout)["result"]
    assert not result["isError"], result
    audit = json.loads(result["content"][0]["text"])
    assert audit["entry_count"] == 1 and not audit["needs_review"]
    workspace_env["UIE_WORKSPACE"] = str(script.parent)
    denied_archive = subprocess.run([sys.executable, str(script)],
                                   input=json.dumps(archive_request)+"\n",
                                   capture_output=True, text=True, timeout=15, env=workspace_env)
    assert denied_archive.returncode == 0
    assert json.loads(denied_archive.stdout)["result"]["isError"]
with tempfile.TemporaryDirectory() as tmp:
    left = pathlib.Path(tmp) / "left.bin"
    right = pathlib.Path(tmp) / "right.bin"
    outside = script
    left.write_bytes(b"AA00")
    right.write_bytes(b"AA01")
    workspace_env["UIE_WORKSPACE"] = tmp
    compare_request = {"jsonrpc":"2.0", "id":10, "method":"tools/call",
                       "params":{"name":"uie_binary_compare",
                                 "arguments":{"arguments":[str(left), str(right)]}}}
    result = subprocess.run([sys.executable,str(script)],
                            input=json.dumps(compare_request)+"\n",
                            capture_output=True, text=True, timeout=15, env=workspace_env)
    assert result.returncode == 0, result.stderr
    answer = json.loads(result.stdout)["result"]
    assert not answer["isError"], answer
    detail = json.loads(answer["content"][0]["text"])
    assert detail["first_different_byte"] == 3 and not detail["identical"]
    compare_request["params"]["arguments"]["arguments"] = [str(left), str(outside)]
    blocked = subprocess.run([sys.executable,str(script)],
                             input=json.dumps(compare_request)+"\n",
                             capture_output=True,text=True,timeout=15,env=workspace_env)
    assert blocked.returncode == 0
    assert json.loads(blocked.stdout)["result"]["isError"]
with tempfile.TemporaryDirectory() as tmp:
    script_path = pathlib.Path(tmp) / "module.py"
    script_path.write_text("def example():\n    return 42\n", encoding="utf-8")
    workspace_env["UIE_WORKSPACE"] = tmp
    structure_request = {"jsonrpc":"2.0","id":11,"method":"tools/call",
                         "params":{"name":"uie_source_report",
                                   "arguments":{"arguments":[str(script_path)]}}}
    allowed_structure = subprocess.run([sys.executable,str(script)],
                                       input=json.dumps(structure_request)+"\n",
                                       capture_output=True,text=True,timeout=15,env=workspace_env)
    assert allowed_structure.returncode == 0, allowed_structure.stderr
    structure = json.loads(allowed_structure.stdout)["result"]
    assert not structure["isError"], structure
    data = json.loads(structure["content"][0]["text"])
    assert data["metrics"]["functions"] == 1
    workspace_env["UIE_WORKSPACE"] = str(script.parent)
    denied_structure = subprocess.run([sys.executable,str(script)],
                                      input=json.dumps(structure_request)+"\n",
                                      capture_output=True,text=True,timeout=15,env=workspace_env)
    assert denied_structure.returncode == 0
    assert json.loads(denied_structure.stdout)["result"]["isError"]
with tempfile.TemporaryDirectory() as tmp:
    sample = pathlib.Path(tmp) / "sample.py"
    sample.write_text("def answer():\n    return 42\n", encoding="utf-8")
    request = {"jsonrpc":"2.0","id":12,"method":"tools/call",
               "params":{"name":"uie_investigate","arguments":{"arguments":[str(sample)]}}}
    workspace_env["UIE_WORKSPACE"] = tmp
    allowed = subprocess.run([sys.executable,str(script)],
                             input=json.dumps(request)+"\n",capture_output=True,text=True,
                             timeout=15,env=workspace_env)
    assert allowed.returncode == 0, allowed.stderr
    answer = json.loads(allowed.stdout)["result"]
    assert not answer["isError"], answer
    report = json.loads(answer["content"][0]["text"])
    assert report["analyses"]["python_source"]["metrics"]["functions"] == 1
    workspace_env["UIE_WORKSPACE"] = str(script.parent)
    denied = subprocess.run([sys.executable,str(script)],
                            input=json.dumps(request)+"\n",capture_output=True,text=True,
                            timeout=15,env=workspace_env)
    assert denied.returncode == 0
    assert json.loads(denied.stdout)["result"]["isError"]
print("PASS: MCP protocol, scoped binary/archive/source investigations and access controls")

with tempfile.TemporaryDirectory() as tmp:
    root = pathlib.Path(tmp)
    (root / "module.py").write_text("def greet():\n    return 'hi'\n")
    workspace_env["UIE_WORKSPACE"] = tmp
    msg = {"jsonrpc":"2.0","id":13,"method":"tools/call","params":{"name":"uie_scan_project","arguments":{"arguments":[tmp]}}}
    ok = subprocess.run([sys.executable,str(script)],input=json.dumps(msg)+"\n",capture_output=True,text=True,timeout=15,env=workspace_env)
    assert ok.returncode == 0, ok.stderr
    result = json.loads(ok.stdout)["result"]
    assert not result["isError"],result
    assert json.loads(result["content"][0]["text"])["file_count"] == 1
    workspace_env["UIE_WORKSPACE"] = str(script.parent)
    bad = subprocess.run([sys.executable,str(script)],input=json.dumps(msg)+"\n",capture_output=True,text=True,timeout=15,env=workspace_env)
    assert json.loads(bad.stdout)["result"]["isError"]
print("PASS: MCP project inventory scoped access")

with tempfile.TemporaryDirectory() as workspace:
    import struct
    pe = pathlib.Path(workspace) / "sample.exe"
    image = bytearray(256)
    image[:2] = b"MZ"
    struct.pack_into("<I", image, 60, 64)
    image[64:68] = b"PE\0\0"
    struct.pack_into("<HHIIIHH", image, 68, 0x8664, 1, 0, 0, 0, 0, 0)
    image[88:96] = b".text\0\0\0"
    struct.pack_into("<IIII", image, 96, 8, 4096, 8, 128)
    pe.write_bytes(image)
    query = {"jsonrpc":"2.0","id":20,"method":"tools/call",
             "params":{"name":"uie_sections","arguments":{"arguments":[str(pe)]}}}
    env = os.environ.copy()
    env["UIE_WORKSPACE"] = workspace
    response = subprocess.run([sys.executable,str(script)],input=json.dumps(query)+"\n",
                              capture_output=True,text=True,timeout=15,env=env)
    assert response.returncode == 0, response.stderr
    data = json.loads(response.stdout)["result"]
    assert not data["isError"], data
    report = json.loads(data["content"][0]["text"])
    assert report["analysis"]["sections"][0]["name"] == ".text"
    env["UIE_WORKSPACE"] = str(script.parent)
    rejected = subprocess.run([sys.executable,str(script)],input=json.dumps(query)+"\n",
                              capture_output=True,text=True,timeout=15,env=env)
    assert rejected.returncode == 0
    assert json.loads(rejected.stdout)["result"]["isError"]
print("PASS: MCP ELF/PE section header access respects workspace scope")

with tempfile.TemporaryDirectory() as workspace:
    project = pathlib.Path(workspace)
    (project / "example.py").write_text("def answer():\n    return 42\n")
    request = {"jsonrpc":"2.0","id":21,"method":"tools/call",
               "params":{"name":"uie_scan_project","arguments":{"arguments":[workspace]}}}
    env = os.environ.copy()
    env["UIE_WORKSPACE"] = workspace
    response = subprocess.run([sys.executable,str(script)],input=json.dumps(request)+"\n",
                              capture_output=True,text=True,timeout=15,env=env)
    assert response.returncode == 0, response.stderr
    payload = json.loads(response.stdout)["result"]
    assert not payload["isError"], payload
    data = json.loads(payload["content"][0]["text"])
    assert data["file_count"] == 1 and data["files"][0]["python"]["functions"] == 1
    env["UIE_WORKSPACE"] = str(script.parent)
    denied = subprocess.run([sys.executable,str(script)],input=json.dumps(request)+"\n",
                            capture_output=True,text=True,timeout=15,env=env)
    assert denied.returncode == 0, denied.stderr
    assert json.loads(denied.stdout)["result"]["isError"]
print("PASS: Project scan MCP workspace boundaries")

with tempfile.TemporaryDirectory() as folder:
    project_root = pathlib.Path(folder)
    (project_root / "main.py").write_text("def run():\n    return 1\n", encoding="utf-8")
    project_request = {"jsonrpc":"2.0","id":15,"method":"tools/call",
                       "params":{"name":"uie_scan_project","arguments":{"arguments":[folder]}}}
    environment = os.environ.copy()
    environment["UIE_WORKSPACE"] = folder
    allowed = subprocess.run([sys.executable,str(script)],
                             input=json.dumps(project_request)+"\n",capture_output=True,
                             text=True,timeout=15,env=environment)
    assert allowed.returncode == 0, allowed.stderr
    result = json.loads(allowed.stdout)["result"]
    assert not result["isError"], result
    inventory = json.loads(result["content"][0]["text"])
    assert inventory["file_count"] == 1
    assert inventory["files"][0]["python"]["functions"] == 1
    environment["UIE_WORKSPACE"] = str(script.parent)
    denied = subprocess.run([sys.executable,str(script)],
                            input=json.dumps(project_request)+"\n",capture_output=True,
                            text=True,timeout=15,env=environment)
    assert denied.returncode == 0
    assert json.loads(denied.stdout)["result"]["isError"]
print("PASS: Project report respects MCP workspace allow/deny")

with tempfile.TemporaryDirectory() as folder:
    sample = pathlib.Path(folder) / "artifact.bin"
    sample.write_bytes(b"Hello reverse engineering\x00password=hunter2\x00")
    message = {"jsonrpc": "2.0", "id": 16, "method": "tools/call",
               "params": {"name": "uie_strings_report",
                          "arguments": {"arguments": [str(sample)]}}}
    env = os.environ.copy()
    env["UIE_WORKSPACE"] = folder
    permitted = subprocess.run([sys.executable,str(script)],input=json.dumps(message)+"\n",
                               text=True,capture_output=True,timeout=15,env=env)
    assert permitted.returncode == 0, permitted.stderr
    result = json.loads(permitted.stdout)["result"]
    assert not result["isError"], result
    values = json.loads(result["content"][0]["text"])["matches"]
    assert any(entry["text"] == "Hello reverse engineering" for entry in values)
    assert any(entry["redacted"] for entry in values)
    env["UIE_WORKSPACE"] = str(script.parent)
    denied = subprocess.run([sys.executable,str(script)],input=json.dumps(message)+"\n",
                            text=True,capture_output=True,timeout=15,env=env)
    assert json.loads(denied.stdout)["result"]["isError"]
print("PASS: scoped redacted binary strings with allowed and denied file paths")

with tempfile.TemporaryDirectory() as workspace:
    manifest = pathlib.Path(workspace) / "Cargo.toml"
    manifest.write_text('[package]\nname="demo"\n[dependencies]\nserde="1"\n')
    message = {"jsonrpc":"2.0","id":31,"method":"tools/call",
               "params":{"name":"uie_dependency_inventory","arguments":{"arguments":[workspace]}}}
    env = os.environ.copy()
    env["UIE_WORKSPACE"] = workspace
    allowed = subprocess.run([sys.executable,str(script)],input=json.dumps(message)+"\n",
                             capture_output=True,text=True,timeout=15,env=env)
    assert allowed.returncode == 0, allowed.stderr
    result = json.loads(allowed.stdout)["result"]
    assert not result["isError"], result
    assert json.loads(result["content"][0]["text"])["declared_count"] == 1
    env["UIE_WORKSPACE"] = str(script.parent)
    denied = subprocess.run([sys.executable,str(script)],input=json.dumps(message)+"\n",
                            capture_output=True,text=True,timeout=15,env=env)
    assert denied.returncode == 0
    assert json.loads(denied.stdout)["result"]["isError"]
print("PASS: scoped offline dependency inventory")

with tempfile.TemporaryDirectory() as workspace:
    root = pathlib.Path(workspace)
    (root / "package.json").write_text('{"name":"test","main":"index.js","devDependencies":{"electron":"35"}}')
    (root / "index.js").write_text('import value from "./module";\n')
    env = os.environ.copy()
    env["UIE_WORKSPACE"] = workspace
    request = {"jsonrpc":"2.0","id":41,"method":"tools/call",
               "params":{"name":"uie_js_report","arguments":{"arguments":[workspace]}}}
    allowed = subprocess.run([sys.executable,str(script)],input=json.dumps(request)+"\n",
                             capture_output=True,text=True,timeout=15,env=env)
    assert allowed.returncode == 0, allowed.stderr
    data = json.loads(allowed.stdout)["result"]
    assert not data["isError"], data
    report = json.loads(data["content"][0]["text"])
    assert report["electron_candidate"] and report["imports_detected"] == 1
    env["UIE_WORKSPACE"] = str(script.parent)
    denied = subprocess.run([sys.executable,str(script)],input=json.dumps(request)+"\n",
                            capture_output=True,text=True,timeout=15,env=env)
    assert denied.returncode == 0
    assert json.loads(denied.stdout)["result"]["isError"]
print("PASS: workspace-scoped JavaScript and Electron report")

with tempfile.TemporaryDirectory() as workspace:
    directory=pathlib.Path(workspace)
    (directory/"package.json").write_text('{"name":"demo","devDependencies":{"electron":"35"}}',encoding="utf-8")
    (directory/"main.js").write_text("ipcMain.handle('open-project',()=>{});\n",encoding="utf-8")
    message={"jsonrpc":"2.0","id":50,"method":"tools/call",
             "params":{"name":"uie_electron_report","arguments":{"arguments":[workspace]}}}
    env=os.environ.copy()
    env["UIE_WORKSPACE"]=workspace
    accepted=subprocess.run([sys.executable,str(script)],input=json.dumps(message)+"\n",capture_output=True,text=True,timeout=15,env=env)
    assert accepted.returncode==0,accepted.stderr
    response=json.loads(accepted.stdout)["result"]
    assert not response["isError"],response
    data=json.loads(response["content"][0]["text"])
    assert data["project"]["electron_dependency"]
    assert data["source_files"][0]["ipc"][0]["channel"]=="open-project"
    env["UIE_WORKSPACE"]=str(script.parent)
    rejected=subprocess.run([sys.executable,str(script)],input=json.dumps(message)+"\n",capture_output=True,text=True,timeout=15,env=env)
    assert rejected.returncode==0
    assert json.loads(rejected.stdout)["result"]["isError"]
print("PASS: Electron MCP IPC inventory and workspace restrictions")

def tool_call(request_id, name, *arguments):
    return {"jsonrpc": "2.0", "id": request_id, "method": "tools/call",
            "params": {"name": name, "arguments": {"arguments": list(arguments)}}}


with tempfile.TemporaryDirectory() as folder:
    import sqlite3

    root = pathlib.Path(folder)
    workspace = root / "workspace"
    workspace.mkdir()
    database = workspace / "demo%20 #.sqlite"
    with sqlite3.connect(database) as connection:
        connection.execute("CREATE TABLE example (id INTEGER)")
    connection.close()
    invalid_database = workspace / "invalid.sqlite"
    invalid_database.write_text("Not a database", encoding="utf-8")
    manifest = workspace / "manifest.json"
    outside = root / "manifest.json"
    for path in (manifest, outside):
        path.write_text('{"name":"example","version":"1","entrypoint":"index.js"}', encoding="utf-8")
    (workspace / "package.json").write_text("[]", encoding="utf-8")

    requests = [
        tool_call(61, "uie_053", str(database)),
        tool_call(62, "uie_053", str(invalid_database)),
        tool_call(63, "uie_017", "'hello'"),
        tool_call(64, "uie_017", "True"),
        tool_call(65, "uie_017", "1e999"),
        tool_call(66, "uie_017", "2 * (x + 1.5)"),
        tool_call(67, "uie_100", str(manifest)),
        tool_call(68, "uie_100", str(outside)),
        tool_call(69, "uie_dependency_inventory", str(workspace)),
        {"jsonrpc": "2.0", "id": 70, "method": "tools/call", "params": ["invalid"]},
        {"jsonrpc": "2.0", "id": 71, "method": "tools/call", "params": {"name": 32}},
        {"jsonrpc": "2.0", "id": 72, "method": "tools/call",
         "params": {"name": "uie_032", "arguments": [1]}},
        {"jsonrpc": "2.0", "id": 73, "method": "ping"},
    ]
    env = dict(os.environ, UIE_WORKSPACE=str(workspace))
    proc = subprocess.run([sys.executable, str(script)],
                          input="".join(json.dumps(req) + "\n" for req in requests),
                          capture_output=True, text=True, timeout=15, env=env)
    assert proc.returncode == 0, proc.stderr
    replies = {reply["id"]: reply for reply in map(json.loads, proc.stdout.splitlines())}

    def answer(request_id):
        result = replies[request_id]["result"]
        assert not result["isError"], result
        return json.loads(result["content"][0]["text"])

    assert [table["name"] for table in answer(61)] == ["example"]
    assert answer(66)["javascript"] == "(2*(x+1.5))"
    assert answer(67)["valid"]
    for request_id in (62, 63, 64, 65, 68, 69, 72):
        assert replies[request_id]["result"]["isError"], replies[request_id]
    for request_id in (70, 71):
        assert replies[request_id]["error"]["code"] == -32602
    assert replies[73]["result"] == {}
print("PASS: safe database paths, numeric translation, workspace validation and malformed tool calls")

# Invalid frames must not interfere with the next well-formed request.
frames = (b'{"jsonrpc":"2.0","id":74,"method":"ping","params":[NaN]}\n'
          + b'\xff\n'
          + b' ' * (8 * 1024 * 1024) + b'{}\n'
          + b'{"jsonrpc":"2.0","id":75,"method":"ping"}\n')
proc = subprocess.run([sys.executable, str(script)], input=frames,
                      capture_output=True, timeout=15)
assert proc.returncode == 0, proc.stderr
replies = list(map(json.loads, proc.stdout.splitlines()))
assert [reply["error"]["code"] for reply in replies[:-1]] == [-32700, -32700, -32600]
assert replies[-1] == {"jsonrpc": "2.0", "id": 75, "result": {}}
print("PASS: malformed and oversized frames do not derail subsequent requests")

# An invalid call and an unexpected tool exception must not end a session.
requests = [tool_call(81, "uie_006", 42), tool_call(82, "uie_032", 0, 0, 2, 3),
            {"jsonrpc": "2.0", "id": 83, "method": "ping"}]
proc = subprocess.run([sys.executable, str(script)],
                      input="".join(json.dumps(req) + "\n" for req in requests),
                      capture_output=True, text=True, timeout=15)
assert proc.returncode == 0, proc.stderr
replies = {reply["id"]: reply["result"] for reply in map(json.loads, proc.stdout.splitlines())}
assert replies[81]["isError"] and "as text" in replies[81]["content"][0]["text"]
assert not replies[82]["isError"] and replies[83] == {}

# Inject an internal error without relying on a specific unsafe input path.
from unittest.mock import patch
import mcp_server
with patch.dict(mcp_server.OPERATIONS, {"006": lambda: object().missing}), patch.object(mcp_server, "response") as send:
    mcp_server.dispatch(tool_call(84, "uie_006"))
    send.assert_called_once_with(84, {"content": [{"type":"text","text":"Tool failed (AttributeError)"}],
                                    "isError":True})
print("PASS: isolated MCP tool errors leave subsequent calls working")
