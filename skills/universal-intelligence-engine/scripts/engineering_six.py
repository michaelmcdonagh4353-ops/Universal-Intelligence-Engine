#!/usr/bin/env python3
"""Batch six: constrained graphics, scene, build and system engineering utilities."""
import argparse
import hashlib
import json
import math
import pathlib
import tempfile
from collections import defaultdict

def finite(x):
    if not isinstance(x,(int,float)) or not math.isfinite(x):
        raise ValueError("Expected finite number")
    return float(x)

def renderer(lights,normal):
    if len(normal)!=3:raise ValueError("Normal must be XYZ")
    n=[finite(x) for x in normal]
    magnitude=math.sqrt(sum(x*x for x in n))
    if magnitude<=0:raise ValueError("Zero normal")
    n=[v/magnitude for v in n]
    channels=[0.0,0.0,0.0]
    for light in lights:
        direction=[finite(x) for x in light["direction"]]
        if len(direction)!=3:raise ValueError("Invalid light direction")
        size=math.sqrt(sum(x*x for x in direction))
        if size<=0:raise ValueError("Invalid light direction")
        intensity=max(0.0,sum(a*b for a,b in zip(n,direction))/size)*finite(light["intensity"])
        for i,value in enumerate(light["color"]):
            if i>=3:raise ValueError("Expected RGB color")
            channels[i]+=intensity*finite(value)
    return {"linear_rgb":channels,"model":"Lambertian diffuse response, no shadows"}

def assets(items):
    seen=set();result=[]
    for item in items:
        asset_id=str(item["id"])
        if asset_id in seen:raise ValueError("Duplicate asset ID")
        seen.add(asset_id)
        result.append({"id":asset_id,"kind":item.get("kind","unknown"),"dependencies":item.get("dependencies",[])})
    unknown=sorted({x for item in result for x in item["dependencies"] if x not in seen})
    return {"assets":result,"missing_dependencies":unknown}

def scene(objects):
    ids=set();errors=[]
    for item in objects:
        key=str(item["id"])
        if key in ids:errors.append("Duplicate object: "+key)
        ids.add(key)
        position=item.get("position",[0,0,0])
        if len(position)!=3 or any(not isinstance(x,(int,float)) or not math.isfinite(x) for x in position):
            errors.append("Invalid position: "+key)
    for item in objects:
        parent=item.get("parent")
        if parent is not None and str(parent) not in ids:errors.append("Missing parent: "+str(parent))
    return {"objects":len(objects),"valid":not errors,"errors":errors}

def shader(base,metallic,roughness):
    if len(base)!=3 or any(not 0<=finite(x)<=1 for x in [*base,metallic,roughness]):
        raise ValueError("PBR values outside [0,1]")
    return {"glsl":("""#version 330 core
uniform vec3 uBase;
uniform float uMetallic;
uniform float uRoughness;
out vec4 fragColor;
void main() { fragColor = vec4(uBase, 1.0); }
"""),"parameters":{"base":base,"metallic":metallic,"roughness":roughness},
            "scope":"Simple unlit shader scaffold; does not implement full PBR"}

def city(seed,width,height,density):
    if type(seed)!=int or not 1<=width<=128 or not 1<=height<=128 or not 0<=density<=1:
        raise ValueError("Invalid city parameters")
    roads=[];buildings=[]
    for y in range(height):
        for x in range(width):
            if x%4==0 or y%4==0:roads.append([x,y])
            else:
                k=((x*73856093)^(y*19349663)^seed)&0xffffffff
                if k/0xffffffff<density:buildings.append({"x":x,"y":y,"floors":1+k%12})
    return {"roads":roads,"buildings":buildings,"scope":"Abstract procedural grid only"}

def atmosphere(elevation,radius=6371000,scale_height=8000):
    if elevation<0 or radius<=0 or scale_height<=0:raise ValueError("Invalid atmosphere")
    density=math.exp(-elevation/scale_height)
    horizon=math.sqrt((radius+elevation)**2-radius**2)
    return {"relative_air_density":density,"horizon_distance_m":horizon,
            "scope":"Single-scale exponential atmosphere approximation"}

def camera(position,target,fov_degrees):
    if len(position)!=3 or len(target)!=3 or not 1<fov_degrees<179:raise ValueError("Invalid camera")
    delta=[finite(b)-finite(a) for a,b in zip(position,target)]
    length=math.sqrt(sum(v*v for v in delta))
    if length<=0:raise ValueError("Camera cannot target its own position")
    return {"forward":[v/length for v in delta],"vertical_fov_degrees":fov_degrees}

def frontend(components):
    if not isinstance(components,list) or len(components)>100:raise ValueError("Invalid components")
    entries=[]
    for item in components:
        name=item["name"]
        if not isinstance(name,str) or not name.isidentifier():raise ValueError("Invalid component name")
        entries.append({"name":name,"props":sorted(set(item.get("props",[])))})
    return {"components":entries,"scope":"Component interface inventory, not full frontend generation"}

def distributed(nodes):
    if not nodes or len(nodes)>1000 or any(finite(x)<=0 for x in nodes):
        raise ValueError("Expected positive node capacities")
    total=sum(nodes)
    return {"capacity":total,"normalized_shares":[v/total for v in nodes],
            "scope":"Static capacity distribution; not a distributed runtime"}

def events(messages,window):
    if window<=0 or len(messages)>50000:raise ValueError("Invalid window")
    counts=defaultdict(int)
    for event in messages:
        bucket=math.floor(finite(event["timestamp"])/window)
        counts[bucket]+=1
    return {"window":window,"counts":[{"bucket":k,"count":v} for k,v in sorted(counts.items())]}

def identity(subject,roles,required):
    if not isinstance(roles,list) or not isinstance(required,list):raise ValueError("Roles must be arrays")
    return {"subject":subject,"allowed":set(required).issubset(set(roles)),"missing":sorted(set(required)-set(roles)),
            "scope":"Local role comparison; no authentication or identity provider"}

def build_matrix(targets,features):
    if len(targets)*len(features)>10000:raise ValueError("Too many build variants")
    return {"variants":[{"target":t,"feature":f} for t in targets for f in features],
            "count":len(targets)*len(features),"scope":"Build variant plan; does not compile"}

def virtual_hardware(memory_mb,cores,frequency_ghz):
    if memory_mb<=0 or cores<=0 or frequency_ghz<=0:raise ValueError("Invalid hardware")
    return {"memory_bytes":int(memory_mb*1048576),"cores":cores,
            "nominal_cycles_per_second":cores*frequency_ghz*1000000000,
            "scope":"Hardware specification calculator, not emulation"}

def instruction_simulator(program,registers=None):
    values=dict(registers or {})
    if len(program)>10000:raise ValueError("Program exceeds instruction limit")
    for ins in program:
        op=ins["op"];target=str(ins["target"]);value=finite(ins.get("value",0))
        if op=="set":values[target]=value
        elif op=="add":values[target]=values.get(target,0)+value
        elif op=="mul":values[target]=values.get(target,0)*value
        else:raise ValueError("Supported operations are set, add and mul")
    return {"registers":values,"scope":"Tiny arithmetic instruction set only"}

TOOLS={"041":renderer,"042":assets,"043":scene,"045":shader,"046":city,
       "048":atmosphere,"050":camera,"052":frontend,"055":distributed,
       "056":events,"058":identity,"059":build_matrix,"062":virtual_hardware,
       "063":instruction_simulator}
def selftest():
    assert renderer([{"direction":[0,0,1],"intensity":1,"color":[1,1,1]}],[0,0,1])["linear_rgb"]==[1,1,1]
    assert assets([{"id":"a"},{"id":"b","dependencies":["a"]}])["missing_dependencies"]==[]
    assert scene([{"id":"a","position":[0,0,0]}])["valid"]
    assert "fragColor" in shader([1,0,0],0,.5)["glsl"]
    assert city(3,8,8,1)["buildings"]
    assert atmosphere(0)["relative_air_density"]==1
    assert camera([0,0,0],[0,0,2],60)["forward"]==[0,0,1]
    assert frontend([{"name":"Button","props":["label"]}])["components"][0]["name"]=="Button"
    assert distributed([1,3])["normalized_shares"]==[.25,.75]
    assert events([{"timestamp":1},{"timestamp":2}],10)["counts"][0]["count"]==2
    assert identity("demo",["viewer"],["editor"])["missing"]==["editor"]
    assert build_matrix(["win","linux"],["release"])["count"]==2
    assert virtual_hardware(1,2,1)["memory_bytes"]==1048576
    assert instruction_simulator([{"op":"set","target":"a","value":2},{"op":"mul","target":"a","value":3}])["registers"]["a"]==6
    print("PASS: fourteen graphics and systems engineering operations")
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("tool",choices=[*TOOLS,"test"])
    p.add_argument("arguments",nargs="?",default="[]")
    a=p.parse_args()
    if a.tool=="test":selftest()
    else:
        arguments=json.loads(a.arguments)
        if not isinstance(arguments,list):p.error("Expected JSON argument array")
        print(json.dumps(TOOLS[a.tool](*arguments),indent=2,allow_nan=False))
