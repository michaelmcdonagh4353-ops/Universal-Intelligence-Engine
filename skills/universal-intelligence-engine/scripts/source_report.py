#!/usr/bin/env python3
"""Read-only Python code structure and call-relationship report. Does not import or run input."""
import argparse
import ast
import hashlib
import json
import pathlib
import tempfile
from collections import Counter

MAX_SOURCE_BYTES=4*1024*1024
MAX_ITEMS=10000

class Analyzer(ast.NodeVisitor):
    def __init__(self):
        self.scopes=[]
        self.definitions=[]
        self.calls=[]
        self.imports=[]
        self.classes=[]
    def visit_Import(self,node):
        for alias in node.names:
            self.imports.append({"module":alias.name,"alias":alias.asname,"line":node.lineno})
    def visit_ImportFrom(self,node):
        for alias in node.names:
            self.imports.append({"module":"."*node.level+(node.module or ""),
                                 "symbol":alias.name,"alias":alias.asname,"line":node.lineno})
    def visit_ClassDef(self,node):
        qual=".".join([*self.scopes,node.name])
        self.classes.append({"name":qual,"line":node.lineno,"bases":[ast.unparse(base) for base in node.bases]})
        self.scopes.append(node.name)
        self.generic_visit(node)
        self.scopes.pop()
    def visit_FunctionDef(self,node):
        self.function(node,"function")
    def visit_AsyncFunctionDef(self,node):
        self.function(node,"async_function")
    def function(self,node,kind):
        qual=".".join([*self.scopes,node.name])
        self.definitions.append({"name":qual,"kind":kind,"line":node.lineno,
                                 "end_line":node.end_lineno,
                                 "parameters":[arg.arg for arg in node.args.posonlyargs+node.args.args+node.args.kwonlyargs],
                                 "docstring":ast.get_docstring(node)})
        self.scopes.append(node.name)
        self.generic_visit(node)
        self.scopes.pop()
    def visit_Call(self,node):
        try:
            target=ast.unparse(node.func)
        except (TypeError,ValueError):
            target="unknown"
        self.calls.append({"source":".".join(self.scopes) or "<module>",
                           "target":target,"line":node.lineno})
        self.generic_visit(node)

def report(path):
    file=pathlib.Path(path).expanduser().resolve(strict=True)
    if not file.is_file():
        raise ValueError("Expected an existing regular file")
    size=file.stat().st_size
    if size>MAX_SOURCE_BYTES:
        raise ValueError("Python source exceeds 4 MiB limit")
    content=file.read_bytes()
    try:
        source=content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("Expected UTF-8 Python source") from exc
    tree=ast.parse(source,filename=file.name)
    visitor=Analyzer()
    visitor.visit(tree)
    if len(visitor.calls)+len(visitor.definitions)+len(visitor.imports)>MAX_ITEMS:
        raise ValueError("Source report exceeds structural item limit")
    discovered={item["name"] for item in visitor.definitions}
    calls=[]
    for item in visitor.calls:
        target=item["target"]
        candidates=[target,item["source"].rsplit(".",1)[0]+"."+target]
        resolution=next((candidate for candidate in candidates if candidate in discovered),None)
        calls.append({**item,"local_definition":resolution})
    return {
        "schema_version":1,
        "source":{"filename":file.name,"size_bytes":size,
                  "sha256":hashlib.sha256(content).hexdigest()},
        "metrics":{"lines":len(source.splitlines()),
                   "functions":len(visitor.definitions),"classes":len(visitor.classes),
                   "imports":len(visitor.imports),"calls":len(calls),
                   "async_functions":sum(t["kind"]=="async_function" for t in visitor.definitions)},
        "imports":visitor.imports,
        "classes":visitor.classes,
        "definitions":visitor.definitions,
        "calls":calls,
        "limitations":["Static Python AST only; does not execute imports or source",
                       "Dynamic calls, decorators, inheritance, and aliases may not resolve",
                       "Local call targets are heuristic and are not a complete call graph"]
    }

def selftest():
    source='''"""Example."""
import json as js
from math import sqrt

def helper(value):
    return value

class Worker:
    def compute(self,x):
        return helper(x)

async def fetch():
    return sqrt(4)
'''
    with tempfile.TemporaryDirectory() as tmp:
        file=pathlib.Path(tmp)/"example.py"
        file.write_text(source,encoding="utf-8")
        result=report(file)
        assert result["metrics"]=={"lines":13,"functions":3,"classes":1,"imports":2,"calls":2,"async_functions":1},result["metrics"]
        assert {x["name"] for x in result["definitions"]}=={"helper","Worker.compute","fetch"}
        assert any(x["target"]=="helper" and x["local_definition"]=="helper" for x in result["calls"])
        assert result["source"]["sha256"]==hashlib.sha256(file.read_bytes()).hexdigest()
        assert report(file)==result
        bad=pathlib.Path(tmp)/"bad.py"
        bad.write_text("def invalid(:\n",encoding="utf-8")
        try:
            report(bad)
        except SyntaxError:
            pass
        else:
            raise AssertionError("Bad syntax incorrectly accepted")
    print("PASS: AST source report, call relationships, imports and parse errors")

def main():
    parser=argparse.ArgumentParser(description="Read-only Python source analysis report")
    parser.add_argument("path",nargs="?")
    parser.add_argument("--test",action="store_true")
    args=parser.parse_args()
    if args.test:selftest()
    elif args.path:print(json.dumps(report(args.path),indent=2,sort_keys=True))
    else:parser.error("Pass a Python file or --test")

if __name__=="__main__":
    main()
