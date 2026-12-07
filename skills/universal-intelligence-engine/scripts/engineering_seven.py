#!/usr/bin/env python3
"""Remaining bounded engineering utilities. No privileged execution, network or AI inference."""
import argparse
import hashlib
import json
import math
import pathlib
import statistics
from collections import defaultdict
def kernel(system_calls):
    names=sorted(set(system_calls))
    if any(not isinstance(x,str) or not x.isidentifier() for x in names):raise ValueError("Invalid syscall name")
    return {"syscalls":[{"number":i,"name":name} for i,name in enumerate(names)],
            "scope":"Syscall interface draft; does not build a kernel"}
def driver(device,registers):
    if not isinstance(device,str) or not device:raise ValueError("Missing device")
    if not isinstance(registers, dict) or not all(isinstance(name, str) and name.strip() for name in registers):
        raise ValueError("Expected a register map with nonempty names")
    offsets = list(registers.values())
    if any(type(offset) is not int or offset < 0 for offset in offsets):
        raise ValueError("Register offsets must be nonnegative integers")
    if len(set(offsets)) != len(offsets):
        raise ValueError("Duplicate register offset")
    return {"device":device,"register_map":[{"name":k,"offset":v} for k,v in sorted(registers.items())],
            "scope":"Driver interface specification, not a kernel driver"}
def hardware(requirements,available):
    if any(not isinstance(v,(int,float)) or v<0 for v in list(requirements.values())+list(available.values())):
        raise ValueError("Hardware values must be nonnegative")
    failures={k:{"required":v,"available":available.get(k,0)} for k,v in requirements.items() if available.get(k,0)<v}
    return {"compatible":not failures,"shortfalls":failures}
def gpu(values,weights):
    if not isinstance(values,list) or not isinstance(weights,list) or len(values)!=len(weights) or len(values)>100000:
        raise ValueError("Vectors require equal bounded length")
    return {"dot_product":math.fsum(float(x)*float(y) for x,y in zip(values,weights)),
            "execution":"CPU reference for parallel kernel, not GPU acceleration"}
def storage(files,block_size):
    if type(block_size)!=int or block_size<=0 or block_size>1048576:raise ValueError("Invalid block size")
    if any(type(size)!=int or size<0 for size in files):raise ValueError("Invalid file size")
    allocated=sum((n+block_size-1)//block_size*block_size for n in files)
    return {"allocated_bytes":allocated,"logical_bytes":sum(files),"overhead_bytes":allocated-sum(files)}
def virtual_machine(cpu,memory_mb,disk_gb):
    if any(type(v)!=int or v<=0 for v in (cpu,memory_mb,disk_gb)):raise ValueError("Invalid VM resources")
    return {"cpus":cpu,"memory_mb":memory_mb,"disk_gb":disk_gb,
            "execution":"Configuration plan only; no VM is created"}
def quantum(gates):
    """One-qubit statevector: X, Z, H, S, T only."""
    a=1+0j;b=0+0j
    if len(gates)>10000:raise ValueError("Too many gates")
    for gate in gates:
        if gate=="X":a,b=b,a
        elif gate=="Z":b=-b
        elif gate=="H":a,b=(a+b)/math.sqrt(2),(a-b)/math.sqrt(2)
        elif gate=="S":b*=1j
        elif gate=="T":b*=complex(math.cos(math.pi/4),math.sin(math.pi/4))
        else:raise ValueError("Unsupported quantum gate")
    return {"p0":abs(a)**2,"p1":abs(b)**2,"scope":"Single-qubit ideal statevector simulator"}
def intelligence_core(goals,capabilities):
    if not isinstance(goals,list) or not isinstance(capabilities,dict):raise ValueError("Invalid goals")
    return {"routing":[{"goal":goal,"available":bool(capabilities.get(goal))} for goal in goals],
            "scope":"Static capability matching without an autonomous agent"}
def agents(tasks,workers):
    if not isinstance(workers,list) or not workers or len(tasks)>10000:raise ValueError("Invalid workers/tasks")
    assignments={str(worker):[] for worker in workers}
    for i,task in enumerate(tasks):assignments[str(workers[i%len(workers)])].append(task)
    return {"assignments":assignments,"scope":"Round-robin allocation, not autonomous coordination"}
def engineering_memory(decisions):
    if not isinstance(decisions,list) or len(decisions)>10000:raise ValueError("Invalid history")
    return {"count":len(decisions),"by_status":dict(sorted(__import__("collections").Counter(str(d.get("status","unknown")) for d in decisions).items())),
            "scope":"In-memory summary, no persistence"}
def local_model(path):
    p=pathlib.Path(path).expanduser().resolve(strict=True)
    if not p.is_file():raise ValueError("Model path is not a file")
    return {"filename":p.name,"size_bytes":p.stat().st_size,
            "scope":"Local model file inspection only; no inference"}
def model_fusion(vectors,weights):
    if not vectors or len(vectors)!=len(weights):raise ValueError("Invalid ensembles")
    length=len(vectors[0])
    if any(len(v)!=length for v in vectors) or any(w<0 for w in weights) or sum(weights)<=0:
        raise ValueError("Incompatible output vectors")
    return {"weighted_outputs":[sum(v[i]*w for v,w in zip(vectors,weights))/sum(weights) for i in range(length)],
            "scope":"Numeric weighted averaging, not AI model inference"}
def verification(claims):
    if not isinstance(claims,list):raise ValueError("Expected claim list")
    return [{"claim":c.get("claim"),"verified":bool(c.get("evidence")),"evidence":c.get("evidence",[])}
            for c in claims]
def test_forge(cases):
    if not isinstance(cases,list) or len(cases)>1000:raise ValueError("Too many test cases")
    return {"test_cases":[{"input":c["input"],"expected":c["expected"]} for c in cases],
            "scope":"Serializable test fixtures; does not execute untrusted code"}
def performance(samples):
    if not samples or len(samples)>100000 or any(not math.isfinite(float(x)) for x in samples):
        raise ValueError("Expected finite samples")
    values=sorted(map(float,samples))
    return {"count":len(values),"mean":statistics.fmean(values),
            "p50":values[(len(values)-1)//2],"p95":values[min(len(values)-1,math.ceil(len(values)*.95)-1)]}
def optimisation(candidates):
    if not isinstance(candidates,list) or not candidates:raise ValueError("No candidates")
    if any("score" not in c or "name" not in c for c in candidates):raise ValueError("Missing fields")
    return {"best":min(candidates,key=lambda c:(float(c["score"]),str(c["name"]))),
            "scope":"Select minimum user-provided score; no optimisation execution"}
def permission(root,requested):
    base=pathlib.Path(root).expanduser().resolve(strict=True)
    if not base.is_dir():raise ValueError("Expected directory")
    target=pathlib.Path(requested).expanduser().resolve(strict=False)
    return {"within_workspace":target.is_relative_to(base),
            "scope":"Path containment check only; not an OS sandbox"}
def reliability(probabilities):
    if any(not isinstance(x,(int,float)) or not 0<=x<=1 for x in probabilities):
        raise ValueError("Expected component failure probabilities")
    success=math.prod(1-float(x) for x in probabilities)
    return {"series_reliability":success,"failure_probability":1-success,
            "assumption":"Independent series components"}
def formal(range_start,range_end,coefficients):
    if type(range_start)!=int or type(range_end)!=int or range_end-range_start>100000 or range_end<range_start:
        raise ValueError("Invalid finite integer domain")
    counterexamples=[]
    for value in range(range_start,range_end+1):
        result=sum(coefficient*(value**power) for power,coefficient in enumerate(coefficients))
        if result<0:
            counterexamples.append(value)
            if len(counterexamples)>=20:break
    return {"nonnegative_over_checked_domain":not counterexamples,
            "counterexamples":counterexamples,"scope":"Exhaustive finite integer-domain check only"}
def vision(pixels):
    if not isinstance(pixels,list) or not pixels or len(pixels)>1000000:raise ValueError("Invalid image")
    values=[float(x) for x in pixels]
    if any(not 0<=v<=255 for v in values):raise ValueError("Pixels must be 0..255")
    return {"average_intensity":statistics.fmean(values),"minimum":min(values),"maximum":max(values),
            "scope":"Grayscale sample statistics, not object recognition"}
def resources(memory_mb,cpu_cores,disk_gb):
    if min(memory_mb,cpu_cores,disk_gb)<0:raise ValueError("Negative resource quantity")
    return {"memory_bytes":int(memory_mb*1048576),"cpu_cores":cpu_cores,
            "disk_bytes":int(disk_gb*1000000000)}
TOOLS={"061":kernel,"064":driver,"065":hardware,"066":gpu,"068":storage,
       "069":virtual_machine,"070":quantum,"071":intelligence_core,"072":agents,
       "073":engineering_memory,"075":local_model,"076":model_fusion,"080":verification,
       "081":test_forge,"082":performance,"083":optimisation,"087":permission,
       "088":reliability,"090":formal,"094":vision,"097":resources}
def selftest():
    import tempfile
    assert kernel(["read","write"])["syscalls"][0]["name"]=="read"
    assert driver("demo",{"cmd":0,"status":4})["register_map"][0]["offset"]==0
    for registers in ({"cmd":0,"status":0}, {"cmd":-1}, {"cmd":True}, {"cmd":"0"}, ["cmd"]):
        try:
            driver("demo", registers)
        except ValueError:
            pass
        else:
            raise AssertionError("Invalid register map was accepted")
    assert hardware({"ram":16},{"ram":32})["compatible"]
    assert gpu([1,2],[3,4])["dot_product"]==11
    assert storage([1,2],4)["allocated_bytes"]==8
    assert virtual_machine(2,512,10)["cpus"]==2
    assert abs(quantum(["H"])["p0"]-.5)<1e-12
    assert intelligence_core(["build"],{"build":True})["routing"][0]["available"]
    assert len(agents(["a","b"],["one","two"])["assignments"]["one"])==1
    assert engineering_memory([{"status":"done"}])["count"]==1
    with tempfile.TemporaryDirectory() as tmp:
        p=pathlib.Path(tmp)/"model.bin";p.write_bytes(b"ok")
        assert local_model(str(p))["size_bytes"]==2
        assert permission(tmp,str(p))["within_workspace"]
    assert model_fusion([[1,3],[3,5]],[1,1])["weighted_outputs"]==[2,4]
    assert verification([{"claim":"yes","evidence":["test"]}])[0]["verified"]
    assert test_forge([{"input":1,"expected":2}])["test_cases"][0]["expected"]==2
    assert performance([1,2,3])["mean"]==2
    assert optimisation([{"name":"b","score":2},{"name":"a","score":1}])["best"]["name"]=="a"
    assert reliability([.1,.2])["series_reliability"]>0.7
    assert formal(0,10,[0,1])["nonnegative_over_checked_domain"]
    assert vision([0,255])["average_intensity"]==127.5
    assert resources(1,2,1)["memory_bytes"]==1048576
    print("PASS: 21 bounded infrastructure, simulation and analysis operations")
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("tool",choices=[*TOOLS,"test"])
    p.add_argument("arguments",nargs="?",default="[]")
    args=p.parse_args()
    if args.tool=="test":selftest()
    else:
        values=json.loads(args.arguments)
        if not isinstance(values,list):p.error("Expected JSON argument array")
        print(json.dumps(TOOLS[args.tool](*values),allow_nan=False,indent=2))
