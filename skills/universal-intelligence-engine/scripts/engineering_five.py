#!/usr/bin/env python3
"""Bounded engineering tools. These are limited implementations, not full engines."""
import argparse,ast,csv,hashlib,json,math,pathlib,re,tempfile
from collections import Counter
from html import escape
def file(path):
 p=pathlib.Path(path).expanduser().resolve(strict=True)
 if not p.is_file():raise ValueError("Expected a file")
 return p
def language(path):
 p=file(path);extensions={".rs":"Rust",".py":"Python",".js":"JavaScript",".ts":"TypeScript",".cpp":"C++",".c":"C",".java":"Java",".kt":"Kotlin",".swift":"Swift",".gd":"GDScript",".cs":"C#",".html":"HTML",".css":"CSS"}
 return {"language":extensions.get(p.suffix.lower(),"unknown"),"method":"file extension"}
def evolution(a,b):
 return {"added":sorted(set(b)-set(a)),"removed":sorted(set(a)-set(b)),"changed":sorted(k for k in a.keys()&b.keys() if a[k]!=b[k])}
def cleanroom(spec):
 if not isinstance(spec,dict) or not isinstance(spec.get("features"),list) or not 1<=len(spec["features"])<=200:raise ValueError("Provide feature list")
 return {"requirements":[{"id":i+1,"feature":v} for i,v in enumerate(spec["features"])],"implemented":False}
def website(title,sections):
 html='<!doctype html><html lang="en"><head><meta charset="utf-8"><title>'+escape(title)+'</title></head><body><main><h1>'+escape(title)+'</h1>'
 for item in sections:
  html+='<section><h2>'+escape(item["heading"])+'</h2><p>'+escape(item["body"])+'</p></section>'
 return {"html":html+"</main></body></html>","scope":"Original static HTML only"}
def application(name,modules):
 if not re.fullmatch("[a-z][a-z0-9_-]{0,30}",name):raise ValueError("Invalid name")
 return {"project":name,"components":sorted(set(modules)),"scope":"Architecture manifest only"}
def game_motion(speed,acceleration,friction,duration,dt):
 if dt<=0 or duration<0 or friction<0 or duration/dt>20000:raise ValueError("Invalid motion")
 count=round(duration/dt)
 for _ in range(count):speed+=(acceleration-friction*speed)*dt
 return {"final_speed":speed,"steps":count}
def translate(expression):
 tree=ast.parse(expression,mode="eval")
 allowed=(ast.Expression,ast.BinOp,ast.UnaryOp,ast.Name,ast.Constant,ast.Load,ast.Add,ast.Sub,ast.Mult,ast.Div,ast.Pow,ast.USub,ast.UAdd)
 if any(not isinstance(n,allowed) for n in ast.walk(tree)):raise ValueError("Unsupported expression")
 def js(n):
  if isinstance(n,ast.Expression):return js(n.body)
  if isinstance(n,ast.Name):return n.id
  if isinstance(n,ast.Constant):
   if type(n.value) not in (int,float) or (type(n.value) is float and not math.isfinite(n.value)):
    raise ValueError("Expected a finite numeric literal")
   return str(n.value)
  if isinstance(n,ast.UnaryOp):return "-("+js(n.operand)+")" if isinstance(n.op,ast.USub) else "+("+js(n.operand)+")"
  if isinstance(n,ast.BinOp):
   if isinstance(n.op,ast.Pow):return "Math.pow("+js(n.left)+","+js(n.right)+")"
   op={ast.Add:"+",ast.Sub:"-",ast.Mult:"*",ast.Div:"/"}[type(n.op)]
   return "("+js(n.left)+op+js(n.right)+")"
  raise ValueError("Unsupported expression")
 return {"python":ast.unparse(tree),"javascript":js(tree),"scope":"Arithmetic expressions only"}
def migrate(config,source,target):
 if source not in ("react","vue","svelte") or target not in ("react","vue","svelte"):raise ValueError("Unsupported framework")
 return {"from":source,"to":target,"preserved":{k:v for k,v in config.items() if k in ("name","version","license")},"manual_migration":True}
def port(filename,platform):
 if platform not in ("macos","windows","linux"):raise ValueError("Unknown target")
 ext=pathlib.PurePath(filename).suffix.lower()
 runtime={".py":"Python interpreter",".js":"JavaScript runtime",".jar":"Java runtime",".wasm":"WebAssembly runtime"}.get(ext)
 return {"source":ext,"target":platform,"recompilation_required":False if runtime else None,
         "runtime":runtime,"basis":"Filename extension only. Native dependencies and runtime compatibility are unverified."}
def binary(path):
 p=file(path);data=p.open("rb").read(64)
 kind="ELF" if data.startswith(b"\x7fELF") else "PE" if data.startswith(b"MZ") else "WASM" if data.startswith(b"\0asm") else "unknown"
 return {"kind":kind,"header":data[:16].hex(),"size":p.stat().st_size}
def symbols(path):
 tree=ast.parse(file(path).read_text(encoding="utf-8"))
 return {"symbols":[{"name":n.name,"line":n.lineno} for n in ast.walk(tree) if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef))]}
def convert(path):
 p=file(path)
 if p.stat().st_size > 4*1024*1024:raise ValueError("Conversion input exceeds 4 MiB")
 if p.suffix==".csv":
  records=[];output_bytes=2
  with p.open(newline="",encoding="utf-8-sig") as f:
   reader=csv.DictReader(f)
   names=reader.fieldnames or []
   if len(names)!=len(set(names)):raise ValueError("Duplicate column names")
   if len(names)>256:raise ValueError("Too many columns")
   for row in reader:
    if len(records)>=10000:raise ValueError("Too many records")
    if None in row or None in row.values():raise ValueError("Row width differs from header")
    encoded=json.dumps(row)
    output_bytes+=len(encoded)+(2 if records else 0)
    if output_bytes>4*1024*1024:raise ValueError('JSON output exceeds 4 MiB')
    records.append(encoded)
    if len(records)*len(names)>100000:raise ValueError("Too many cells")
  return {"format":"json","content":"["+", ".join(records)+"]"}
 if p.suffix==".json":
  from io import StringIO
  rows=json.loads(p.read_text(encoding="utf-8"))
  if not isinstance(rows,list) or not rows or len(rows)>10000 or any(not isinstance(x,dict) for x in rows):raise ValueError("Expected record array")
  headers=list(dict.fromkeys(k for row in rows for k in row))
  if len(headers)>256 or len(headers)*len(rows)>100000:raise ValueError("Too many columns or cells")
  stream=StringIO();writer=csv.DictWriter(stream,fieldnames=headers);writer.writeheader();writer.writerows(rows)
  return {"format":"csv","content":stream.getvalue()}
 raise ValueError("Only JSON records and CSV supported")
def digest(paths):
 if not isinstance(paths,list) or len(paths)>100:raise ValueError("Expected up to 100 file paths")
 entries=[]
 for p in paths:
  q=file(p)
  with q.open("rb") as f: checksum=hashlib.file_digest(f,"sha256").hexdigest()
  entries.append({"filename":q.name,"sha256":checksum})
 return {"entries":entries,"scope":"Digest list only"}
def hitpoints(health,damage,shield):
 if min(health,damage,shield)<0:raise ValueError("Nonnegative inputs required")
 blocked=min(damage,shield)
 return {"health":max(0,health-damage+blocked),"shield":shield-blocked}
def npc(states,transitions,current,event):
 if current not in states:raise ValueError("Unknown state")
 next_state=transitions.get(current,{}).get(event,current)
 if next_state not in states:raise ValueError("Unknown transition")
 return {"state":next_state,"changed":next_state!=current}
def packets(sequence):
 if any(type(x)!=int or x<0 for x in sequence):raise ValueError("Invalid sequence")
 return {"received":len(sequence),"duplicates":len(sequence)-len(set(sequence)),"out_of_order":sum(a>b for a,b in zip(sequence,sequence[1:]))}
def economy(balance,income,cost,periods):
 if not 0<=periods<=10000:raise ValueError("Invalid periods")
 return {"balances":[balance+i*(income-cost) for i in range(periods+1)]}
def destruction(health,impacts):
 if health<0 or any(x<0 for x in impacts):raise ValueError("Invalid damage")
 remain=health;at=None
 for i,impact in enumerate(impacts):
  remain=max(0,remain-impact)
  if remain==0 and at is None:at=i
 return {"remaining":remain,"destroyed":remain==0,"impact_index":at}
def difficulty(wins,losses,target=0.5):
 if min(wins,losses)<0 or not 0<target<1:raise ValueError("Invalid values")
 rate=wins/(wins+losses) if wins+losses else target
 return {"win_rate":rate,"multiplier":max(.5,min(1.5,1+rate-target))}
def material(rgb,metallic,roughness):
 if len(rgb)!=3 or any(not 0<=x<=1 for x in [*rgb,metallic,roughness]):raise ValueError("Invalid PBR factors")
 return {"baseColorFactor":[*rgb,1],"metallicFactor":metallic,"roughnessFactor":roughness}
def api(endpoints):
 paths={}
 for item in endpoints:
  path=item["path"];method=item["method"].lower()
  if not re.fullmatch(r"/[a-zA-Z0-9_/-]{0,100}",path) or method not in ("get","post","put","delete","patch"):raise ValueError("Invalid endpoint")
  paths.setdefault(path,{})[method]={"responses":{"200":{"description":"Success"}}}
 return {"openapi":"3.0.3","info":{"title":"Generated contract","version":"0.1.0"},"paths":paths}
TOOLS={"004":language,"007":evolution,"011":cleanroom,"012":website,"013":application,"014":game_motion,"017":translate,"018":migrate,"019":port,"021":binary,"022":symbols,"026":convert,"027":digest,"031":hitpoints,"034":npc,"036":packets,"037":economy,"039":destruction,"040":difficulty,"044":material,"054":api}
def selftest():
 with tempfile.TemporaryDirectory() as tmp:
  base=pathlib.Path(tmp);p=base/"x.py";p.write_text("def hello():\n return 2\n")
  assert language(str(p))["language"]=="Python"
  assert symbols(str(p))["symbols"][0]["name"]=="hello"
  assert digest([str(p)])["entries"][0]["sha256"]
  binaryfile=base/"bin";binaryfile.write_bytes(b"\x7fELF")
  assert binary(str(binaryfile))["kind"]=="ELF"
  csvfile=base/"data.csv";csvfile.write_text("name\nA\n")
  assert json.loads(convert(str(csvfile))["content"])[0]["name"]=="A"
  for invalid in ("name,name\nA,B\n","name\nA,B\n","a,b\nA\n","name\n"+"x\n"*10001):
   csvfile.write_text(invalid)
   try:convert(str(csvfile))
   except ValueError:pass
   else:raise AssertionError("Malformed or excessive CSV accepted")
  large=base/"large.bin";large.write_bytes(b"abc"*500000)
  assert digest([str(large)])["entries"][0]["sha256"]==hashlib.sha256(b"abc"*500000).hexdigest()
  js=base/"data.json";js.write_text('[{"name":"A"}]')
  assert "name" in convert(str(js))["content"]
 assert evolution({"a":1},{"a":2})["changed"]==["a"]
 assert cleanroom({"features":["Login"]})["requirements"][0]["feature"]=="Login"
 assert "&amp;" in website("Test",[{"heading":"a&b","body":"test"}])["html"]
 assert application("demo",["ui"])["components"]==["ui"]
 assert game_motion(0,1,0,1,.1)["final_speed"]>0
 assert "Math.pow" in translate("a ** 2")["javascript"]
 assert migrate({"name":"p"},"react","vue")["manual_migration"]
 assert port("a.exe","linux")["recompilation_required"] is None
 assert port("app.py","macos")["runtime"]=="Python interpreter"
 assert hitpoints(100,50,10)["health"]==60
 assert npc(["idle","run"],{"idle":{"go":"run"}},"idle","go")["state"]=="run"
 assert packets([1,2,2])["duplicates"]==1
 assert economy(100,10,5,2)["balances"]==[100,105,110]
 assert destruction(5,[6])["destroyed"]
 assert difficulty(5,5)["multiplier"]==1
 assert material([1,0,0],0,.5)["roughnessFactor"]==.5
 assert api([{"method":"GET","path":"/ping"}])["paths"]["/ping"]["get"]
 print("PASS: 21 additional bounded engineering operations")
if __name__=="__main__":
 p=argparse.ArgumentParser();p.add_argument("tool",choices=[*TOOLS,"test"]);p.add_argument("arguments",nargs="?",default="[]");a=p.parse_args()
 if a.tool=="test":selftest()
 else:
  args=json.loads(a.arguments)
  if not isinstance(args,list):p.error("Expected JSON argument array")
  print(json.dumps(TOOLS[a.tool](*args),indent=2))
