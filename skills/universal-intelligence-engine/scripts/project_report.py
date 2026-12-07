#!/usr/bin/env python3
"""Bounded read-only project inventory."""
import argparse,hashlib,json,pathlib,tempfile
import binary_report,source_report
SKIP={".git","node_modules","target",".venv","venv","__pycache__","dist","build"}
def scan(directory,limit=500):
 root=pathlib.Path(directory).expanduser().resolve(strict=True)
 if not root.is_dir() or type(limit)!=int or not 1<=limit<=500:raise ValueError("Invalid directory/limit")
 entries=[];skipped=0;total=0
 def traverse(folder,depth=0):
  if depth>64: return
  for child in sorted(folder.iterdir(),key=lambda item:item.name):
   if child.is_symlink(): continue
   if child.is_dir():
    if child.name not in SKIP:yield from traverse(child,depth+1)
   elif child.is_file():yield child
 for p in traverse(root):
  if len(entries)>=limit:skipped+=1;break
  size=p.stat().st_size
  if size>8*1024*1024 or total+size>128*1024*1024:skipped+=1;continue
  total+=size
  entry={"path":p.relative_to(root).as_posix(),"bytes":size,"sha256":binary_report.file_digest(p)}
  if p.suffix==".py":
   try:entry["python"]=source_report.report(p)["metrics"]
   except (SyntaxError,UnicodeError,ValueError) as e:entry["parse_error"]=str(e)[:150]
  entries.append(entry)
 return {"file_count":len(entries),"bytes_inspected":total,"files":entries,"truncated":bool(skipped),
         "inventory_sha256":hashlib.sha256(json.dumps(entries,sort_keys=True).encode()).hexdigest(),
         "scope":"Read-only, max 500 files/128 MiB, symlinks and build directories skipped"}
def selftest():
 with tempfile.TemporaryDirectory() as d:
  p=pathlib.Path(d)/"test.py"
  p.write_text("def f():\n    return 1\n")
  result=scan(d)
  assert result["file_count"]==1 and result["files"][0]["python"]["functions"]==1
  assert scan(d)==result
 print("PASS: bounded project scan")
if __name__=="__main__":
 p=argparse.ArgumentParser()
 p.add_argument("directory",nargs="?")
 p.add_argument("--test",action="store_true")
 a=p.parse_args()
 if a.test:selftest()
 elif a.directory:print(json.dumps(scan(a.directory),indent=2))
 else:p.error("Directory required")
