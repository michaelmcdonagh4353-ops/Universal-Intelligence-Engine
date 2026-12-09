"""Local game-porting utilities. Run with --help or list."""
import argparse
import ast
from collections import Counter
import hashlib
import html
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import sys
import zipfile

TOOLS = {}
LIMIT = 16 << 20


def tool(f):
    TOOLS[f.__name__] = f
    return f


def check(condition, message):
    if not condition:
        raise ValueError(message)


def raw(p):
    check(p.is_file(), "Expected a regular file")
    with p.open("rb") as f:
        data = f.read(LIMIT + 1)
    check(len(data) <= LIMIT, "Input exceeds 16 MiB")
    return data


def obj(p):
    return json.loads(raw(p))


def save(path, data):
    check(path is not None, "Specify --out NEW_FILE")
    with path.open("xb") as f:
        f.write(data)
    return {"output": str(path), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


@tool
def EngineDetect(p, o):
    """Detect engine markers in an APK/ZIP or a Unity ProjectVersion.txt."""
    if p.name == "ProjectVersion.txt":
        m = re.search(rb"(?m)^m_EditorVersion: ([\w.]+)", raw(p))
        check(m, "No Unity editor version declaration")
        return {"engine": "Unity", "version": m[1].decode(), "evidence": "m_EditorVersion"}
    with zipfile.ZipFile(p) as z:
        check(len(z.filelist) <= 100000, "Too many archive entries")
        patterns = {"Unity": ("libunity.so",), "Godot": ("libgodot_android.so", "libgodot.so"), "Unreal": ("libue4.so", "libunreal.so")}
        entries = z.namelist()
        matches = {k: hits for k, names in patterns.items() if (hits := [n for n in entries if n.lower().split("/")[-1] in names][:20])}
        data_markers = [n for n in entries if n.lower().startswith("assets/bin/data/")][:20]
        if data_markers:
            matches.setdefault("Unity", []).extend(data_markers)
        backends = sorted({backend for n in entries for marker, backend in (("libil2cpp.so", "IL2CPP"), ("libmonobdwgc-2.0.so", "Mono")) if n.lower().rsplit("/", 1)[-1] == marker})
        return {"matches": matches, "version": None, "backend_markers": backends}


@tool
def BinaryAnalyzer(p, o):
    """Report executable headers, sections when supported, and a file digest."""
    import investigate
    return investigate.investigate(p)


def arithmetic(p):
    # WebAssembly straight-line expression fragment, with canonical one-byte immediates.
    data = raw(p)
    check(0 < len(data) <= 4096, "Expected 1..4096 expression bytes")
    i, stack, ops, lines = 0, [], [], []
    while i < len(data):
        start, code = i, data[i]
        i += 1
        if code == 11:
            check(i == len(data) and len(stack) == 1, "Expected one result at final end")
            return ops + [{"offset": start, "instruction": "end"}], lines, stack[0]
        if code == 65:
            check(i < len(data) and data[i] < 128, "Only one-byte signed LEB constants supported")
            val = data[i] if data[i] < 64 else data[i] - 128
            i += 1
            stack.append(str(val))
            name = f"i32.const {val}"
        else:
            table = {106: ("i32.add", "+"), 107: ("i32.sub", "-"), 108: ("i32.mul", "*")}
            check(code in table and len(stack) >= 2, "Unsupported opcode or stack underflow")
            name, symbol = table[code]
            b, a = stack.pop(), stack.pop()
            v = f"t{len(lines)}"
            lines.append(f"{v} = wrap_i32({a} {symbol} {b})")
            stack.append(v)
        ops.append({"offset": start, "instruction": name})
    raise ValueError("Missing final end")


@tool
def AssemblyAnalyzer(p, o):
    """Decode arithmetic WebAssembly expression bytes with offsets."""
    return arithmetic(p)[0]


@tool
def DecompilerEngine(p, o):
    """Lift the supported WebAssembly expression subset to wrapping-i32 pseudocode."""
    _, lines, result = arithmetic(p)
    return {"pseudocode": "\n".join(lines + ["return " + result])}


@tool
def SourceReconstructor(p, o):
    """Normalise a Python source file using its syntax tree. Comments are discarded."""
    return save(o, (ast.unparse(ast.parse(raw(p))) + "\n").encode())


@tool
def RustTranslator(p, o):
    """Translate a signed 64-bit integer arithmetic expression to a Rust function."""
    def expr(n):
        if isinstance(n, ast.Constant) and type(n.value) is int and 0 <= n.value < 2**63:
            return str(n.value) + "i64"
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
            return "(" + expr(n.operand) + ").wrapping_neg()"
        ops = {ast.Add: "wrapping_add", ast.Sub: "wrapping_sub", ast.Mult: "wrapping_mul"}
        check(isinstance(n, ast.BinOp) and type(n.op) in ops, "Use integer literals and +, -, * only")
        return "(" + expr(n.left) + ")." + ops[type(n.op)] + "(" + expr(n.right) + ")"
    result = expr(ast.parse(raw(p), mode="eval").body)
    return save(o, ("pub fn value() -> i64 { " + result + " }\n").encode())


@tool
def TypeRecovery(p, o):
    """Infer observed field types and optional fields from a JSON array of records."""
    rows = obj(p)
    check(isinstance(rows, list) and rows and all(isinstance(x, dict) for x in rows), "Expected nonempty array of objects")
    fields = {}
    for row in rows:
        for k, v in row.items():
            fields.setdefault(k, Counter())[type(v).__name__] += 1
    return {k: {"observed": dict(c), "missing": len(rows)-sum(c.values())} for k,c in fields.items()}


@tool
def DependencyMapper(p, o):
    """Read package.json dependency edges, retaining scope and declared ranges."""
    doc = obj(p)
    return [{"from":doc.get("name"), "to":k, "range":v, "scope":scope}
            for scope in ("dependencies","devDependencies","peerDependencies","optionalDependencies")
            for k,v in doc.get(scope, {}).items()]


@tool
def AssetImporter(p, o):
    """Copy a single exported asset without modification and report its SHA-256."""
    return save(o, raw(p))


@tool
def TextureConverter(p, o):
    """Convert PNG, JPEG or WebP to PNG using Pillow (optional dependency)."""
    from PIL import Image
    import io
    with Image.open(io.BytesIO(raw(p)), formats=["PNG","JPEG","WEBP"]) as im:
        check(im.width*im.height <= 16000000 and not getattr(im,"is_animated",False), "Expected one image up to 16 megapixels")
        buf = io.BytesIO()
        im.convert("RGBA").save(buf, "PNG")
        return save(o, buf.getvalue())


@tool
def ModelConverter(p, o):
    """Convert position-only triangular Wavefront OBJ geometry to ASCII PLY."""
    vertices, faces = [], []
    for line in raw(p).decode().splitlines():
        w = line.partition("#")[0].split()
        if not w: continue
        if w[0] == "v" and len(w) == 4:
            xyz = list(map(float,w[1:]))
            check(all(map(math.isfinite,xyz)), "Invalid vertex")
            vertices.append(" ".join(map(str,xyz)))
        elif w[0] == "f" and len(w) == 4:
            ids = [int(s)-1 for s in w[1:]]
            check(all(0 <= i < len(vertices) for i in ids), "Invalid face index")
            faces.append("3 " + " ".join(map(str,ids)))
        elif w[0] not in ("o","g","s"):
            raise ValueError("Only position-only triangular OBJ is supported")
    check(vertices and faces, "Empty mesh")
    header = ["ply","format ascii 1.0",f"element vertex {len(vertices)}","property float x","property float y","property float z",f"element face {len(faces)}","property list uchar int vertex_indices","end_header"]
    return save(o, ("\n".join(header+vertices+faces)+"\n").encode())


@tool
def AnimationConverter(p, o):
    """Rename joints and animation targets in a glTF 2 JSON skeleton by node name."""
    d = obj(p)
    g, mapping = d["gltf"], d["rename"]
    check(g["asset"]["version"]=="2.0" and g.get("skins") and g.get("animations"), "Expected animated skinned glTF")
    nodes = g["nodes"]
    names = [n.get("name") for n in nodes]
    check(all(names.count(k)==1 and isinstance(v,str) and v for k,v in mapping.items()), "Unknown, ambiguous or empty joint name")
    new = [mapping.get(n,n) for n in names if n is not None]
    check(len(set(new))==len(new), "Node name collision")
    for n in nodes:
        if n.get("name") in mapping: n["name"] = mapping[n["name"]]
    return save(o, json.dumps(g).encode())


@tool
def ShaderTranslator(p, o):
    """Translate a constant-colour GLSL vec4 expression into a WGSL fragment shader."""
    num = r"[+-]?(?:\d+\.\d*|\d*\.\d+|\d+)"
    match = re.fullmatch(r"\s*vec4\s*\(\s*("+num+r")\s*,\s*("+num+r")\s*,\s*("+num+r")\s*,\s*("+num+r")\s*\)\s*",raw(p).decode())
    check(match,"Expected vec4(r,g,b,a) with decimal literals")
    values = [float(x) for x in match.groups()]
    check(all(math.isfinite(x) and abs(x)<3.4e38 for x in values), "Outside f32 range")
    return save(o, ("@fragment fn main() -> @location(0) vec4<f32> { return vec4<f32>("+", ".join(map(str,values))+"); }\n").encode())


@tool
def SceneRebuilder(p, o):
    """Create a glTF 2 transform hierarchy with translations, quaternion rotations and scales from parent-first named nodes."""
    nodes, roots = [], []
    for i,item in enumerate(obj(p)["nodes"]):
        parent=item.get("parent")
        def vector(key, default):
            v = item.get(key, default)
            check(isinstance(v, list) and len(v) == len(default) and all(type(x) in (int, float) and math.isfinite(x) for x in v), "Invalid " + key)
            return v
        t = vector("translation", [0, 0, 0])
        r = vector("rotation", [0, 0, 0, 1])
        scale = vector("scale", [1, 1, 1])
        norm = math.hypot(*r)
        check(norm > 0 and math.isfinite(norm), "Invalid rotation quaternion")
        nodes.append({"name":str(item["name"]), "translation":t, "rotation":[x/norm for x in r], "scale":scale})
        if parent is None: roots.append(i)
        else:
            check(type(parent) is int and 0<=parent<i,"Parent must precede child")
            nodes[parent].setdefault("children",[]).append(i)
    check(nodes,"Empty scene")
    return save(o,json.dumps({"asset":{"version":"2.0"},"scene":0,"scenes":[{"nodes":roots}],"nodes":nodes}).encode())


@tool
def PhysicsTranslator(p, o):
    """Convert box collider dimensions and centre offsets from centimetres to metres."""
    def metres(a,positive):
        check(isinstance(a,list) and len(a)==3 and all(type(x) in (int,float) and math.isfinite(x) and (not positive or x>0) for x in a),"Invalid collider vector")
        return [x/100 for x in a]
    return [{"shape":"box","size_m":metres(b["size_cm"],True),"center_m":metres(b["center_cm"],False)} for b in obj(p)["boxes"]]


@tool
def GameplayMapper(p, o):
    """Count observed state transitions in an ordered JSON state trace."""
    states=obj(p)
    check(isinstance(states,list) and all(isinstance(s,str) for s in states),"Expected string array")
    return [{"from":a,"to":b,"count":n} for (a,b),n in Counter(zip(states,states[1:])).items()]


@tool
def UIRebuilder(p, o):
    """Build static HTML buttons and labels from a JSON widget array."""
    tags={"button":"button","label":"span"}
    parts=['<!doctype html><meta charset="utf-8"><main>']
    for w in obj(p)["widgets"]:
        tag=tags[w["kind"]]
        parts.append(f"<{tag}>{html.escape(w['text'])}</{tag}>")
    return save(o,("\n".join(parts)+"\n</main>\n").encode())


@tool
def BehaviourValidator(p, o):
    """Compare two ordered JSON event traces, including missing or extra events."""
    d=obj(p)
    a,b=d["reference"],d["ported"]
    check(isinstance(a,list) and isinstance(b,list),"Expected two event arrays")
    key=lambda v: json.dumps(v,sort_keys=True,allow_nan=False)
    first=next((i for i,(x,y) in enumerate(zip(a,b)) if key(x)!=key(y)), None)
    if first is None and len(a)!=len(b):first=min(len(a),len(b))
    return {"equal":first is None,"first_difference":first,"reference_events":len(a),"ported_events":len(b)}


@tool
def AndroidBuilder(p, o):
    """Build a trusted cargo-apk project with its local Android SDK/NDK. Runs build scripts."""
    check(p.name=="Cargo.toml" and p.is_file(),"Expected the trusted project's Cargo.toml")
    cargo=shutil.which("cargo")
    check(cargo,"Install Cargo and cargo-apk first")
    subprocess.run([cargo,"apk","build","--release"],cwd=p.resolve().parent,check=True,stdout=sys.stderr)
    return {"build":"completed","project":str(p.resolve().parent)}


@tool
def ReconstructionVerifier(p, o):
    """Compare two JSON path-to-SHA256 manifests and count exact matches."""
    d=obj(p)
    a,b=d["reference"],d["ported"]
    for mapping in (a,b):
        check(isinstance(mapping,dict) and all(isinstance(v,str) and re.fullmatch("[a-f0-9]{64}",v) for v in mapping.values()),"Expected SHA-256 manifests")
    common=a.keys() & b.keys()
    return {"matched":sum(a[k]==b[k] for k in common),"changed":sorted(k for k in common if a[k]!=b[k]),"missing":sorted(a.keys()-b.keys()),"extra":sorted(b.keys()-a.keys())}


@tool
def AutomaticGameReconstruction(p, o):
    """Generate a Rust 3D game project from a source-owned declarative scene export."""
    from game_reconstruct import reconstruct
    return reconstruct(p, o)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tool",choices=["list",*TOOLS])
    parser.add_argument("input",nargs="?",type=Path)
    parser.add_argument("--out",type=Path)
    args=parser.parse_args()
    try:
        if args.tool=="list": result={name:f.__doc__ for name,f in TOOLS.items()}
        else:
            check(args.input is not None,"Provide an input path")
            result=TOOLS[args.tool](args.input,args.out)
        print(json.dumps(result,indent=2,allow_nan=False))
    except (ValueError,TypeError,KeyError,IndexError,OSError,ImportError,zipfile.BadZipFile,subprocess.CalledProcessError,SyntaxError,RecursionError) as e:
        parser.exit(1,f"{args.tool}: {e}\n")


if __name__=="__main__":
    main()
