#!/usr/bin/env python3
"""More bounded, deterministic engineering functions. Python 3.11+."""
import argparse
import ast
import base64
import difflib
import hashlib
import json
import math
import pathlib
import re
import statistics
import tempfile
import time

def feature_intelligence(text):
    if not isinstance(text, str):
        raise ValueError("Expected feature requirements as text")
    lines = [line.strip().lstrip("-* ").strip() for line in text.splitlines()]
    features = [line for line in lines if line and not line.startswith("#")]
    if len(features) > 500:
        raise ValueError("Too many feature requirements")
    return [{"id":i+1,"requirement":line,"testable":bool(re.search(r"\b(should|must|shall|when|given)\b",line,re.I))} for i,line in enumerate(features)]

def feasibility(tasks, capacities):
    if not isinstance(tasks, dict) or not isinstance(capacities,dict):
        raise ValueError("Expected two dictionaries")
    missing = sorted(str(key) for key,value in tasks.items() if not capacities.get(key,False))
    return {"feasible":not missing,"missing_capabilities":missing}

def behaviour_equivalence(observed,expected):
    if not isinstance(observed,list) or not isinstance(expected,list):
        raise ValueError("Expected JSON arrays")
    pairs = min(len(observed),len(expected))
    differences = [{"index":i,"observed":observed[i],"expected":expected[i]} for i in range(pairs) if observed[i]!=expected[i]]
    if len(observed)!=len(expected):
        differences.append({"length_mismatch":{"observed":len(observed),"expected":len(expected)}})
    return {"equal":not differences,"differences":differences[:100],"total_differences":len(differences)}

def api_compatibility(openapi_document):
    if not isinstance(openapi_document,dict) or not str(openapi_document.get("openapi","")).startswith("3."):
        raise ValueError("Expected an OpenAPI 3.x dictionary")
    paths = openapi_document.get("paths",{})
    if not isinstance(paths,dict): raise ValueError("Invalid paths")
    methods = {"get","put","post","delete","patch","head","options","trace"}
    result = [{"method":method.upper(),"path":path} for path,ops in paths.items() if isinstance(ops,dict) for method in ops if method in methods]
    return sorted(result,key=lambda item:(item["path"],item["method"]))

def feature_comparison(current,reference):
    current,reference=set(current),set(reference)
    return {"shared":sorted(current&reference),"missing":sorted(reference-current),"extra":sorted(current-reference),
            "coverage":len(current&reference)/len(reference) if reference else 1.0}

def animation_intelligence(keys,frame):
    if not isinstance(keys,list) or len(keys)<2: raise ValueError("At least two keyframes required")
    points = sorted((float(k["frame"]),float(k["value"])) for k in keys)
    if len({p[0] for p in points})!=len(points): raise ValueError("Duplicate keyframe position")
    t = float(frame)
    if t<=points[0][0]: return {"value":points[0][1]}
    if t>=points[-1][0]: return {"value":points[-1][1]}
    for (a,va),(b,vb) in zip(points,points[1:]):
        if a<=t<=b: return {"value":va+(vb-va)*(t-a)/(b-a)}
    raise AssertionError("Interpolation failure")

def navigation_intelligence(grid,start,goal):
    from collections import deque
    if not grid or not all(isinstance(row,list) and len(row)==len(grid[0]) for row in grid):
        raise ValueError("Grid must be rectangular")
    w,h=len(grid[0]),len(grid)
    if w*h>200000: raise ValueError("Grid too large")
    start=tuple(start);goal=tuple(goal)
    if any(len(p)!=2 or not (0<=p[0]<w and 0<=p[1]<h) for p in (start,goal)):
        raise ValueError("Invalid coordinates")
    if grid[start[1]][start[0]] or grid[goal[1]][goal[0]]:
        return {"found":False,"path":[]}
    trail={start:None};pending=deque([start])
    while pending and goal not in trail:
        x,y=pending.popleft()
        for new in ((x+1,y),(x-1,y),(x,y+1),(x,y-1)):
            nx,ny=new
            if 0<=nx<w and 0<=ny<h and not grid[ny][nx] and new not in trail:
                trail[new]=(x,y);pending.append(new)
    if goal not in trail: return {"found":False,"path":[]}
    route=[];cursor=goal
    while cursor is not None: route.append(list(cursor));cursor=trail[cursor]
    return {"found":True,"path":route[::-1]}

def memory_architect(objects,byte_limit):
    values=[int(x) for x in objects]
    if any(x<0 for x in values) or byte_limit<0:
        raise ValueError("Negative sizes not supported")
    return {"total_bytes":sum(values),"within_limit":sum(values)<=byte_limit,"peak_object":max(values,default=0)}

def state_intelligence(events,initial):
    if not isinstance(initial,dict): raise ValueError("Initial state must be an object")
    state=dict(initial)
    if len(events)>10000:raise ValueError("Too many events")
    for event in events:
        if event.get("op")=="set" and isinstance(event.get("key"),str):
            state[event["key"]]=event.get("value")
        elif event.get("op")=="remove" and isinstance(event.get("key"),str):
            state.pop(event["key"],None)
        else: raise ValueError("Invalid event")
    return state

def regression_intelligence(old,new,tolerance=0.0):
    if tolerance<0:raise ValueError("Tolerance must be nonnegative")
    if set(old)!=set(new):raise ValueError("Metric keys differ")
    return {"regressions":{key:{"old":old[key],"new":new[key]} for key in old if new[key]>old[key]+tolerance},
            "tested_metrics":len(old)}

def accessibility_intelligence(markup):
    from html.parser import HTMLParser
    class Inspect(HTMLParser):
        def __init__(self):
            super().__init__();self.issues=[];self.images=0
        def handle_starttag(self,tag,attributes):
            attrs=dict(attributes)
            if tag=="img":
                self.images+=1
                if "alt" not in attrs:self.issues.append("Image missing alt attribute")
            if tag=="html" and not attrs.get("lang"):self.issues.append("HTML element missing lang")
    checker=Inspect();checker.feed(markup)
    return {"images":checker.images,"issues":checker.issues,"issue_count":len(checker.issues),
            "scope":"Basic HTML checks only, not a WCAG audit"}

def mathematics_engine(coefficients,x):
    if not isinstance(coefficients,list) or len(coefficients)>1000:raise ValueError("Invalid coefficients")
    value=0.0
    for coefficient in coefficients[::-1]:
        value=value*float(x)+float(coefficient)
    return {"value":value}

TOOLS={"006":feature_intelligence,"009":feasibility,"016":behaviour_equivalence,
       "020":api_compatibility,"029":feature_comparison,"035":animation_intelligence,
       "038":navigation_intelligence,"067":memory_architect,"057":state_intelligence,
       "084":regression_intelligence,"089":accessibility_intelligence,"092":mathematics_engine}

def selftest():
    assert feature_intelligence("must compile\nshould run")[0]["testable"]
    assert feasibility({"gpu":True},{"gpu":True})["feasible"]
    assert behaviour_equivalence([1,2],[1,3])["total_differences"]==1
    assert api_compatibility({"openapi":"3.0.0","paths":{"/ping":{"get":{}}}})[0]["method"]=="GET"
    assert feature_comparison(["a"],["a","b"])["missing"]==["b"]
    assert animation_intelligence([{"frame":0,"value":0},{"frame":10,"value":20}],5)["value"]==10
    assert navigation_intelligence([[0,0],[1,0]],[0,0],[1,1])["path"]==[[0,0],[1,0],[1,1]]
    assert memory_architect([2,3],5)["within_limit"]
    assert state_intelligence([{"op":"set","key":"x","value":2}],{"x":1})["x"]==2
    assert regression_intelligence({"time":5},{"time":7})["regressions"]["time"]["new"]==7
    assert accessibility_intelligence('<html><img src="x"></html>')["issue_count"]==2
    assert mathematics_engine([1,2,3],2)["value"]==17
    print("PASS: twelve deterministic engineering operations")

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("tool",choices=[*TOOLS,"test"])
    parser.add_argument("arguments",nargs="?",default="[]")
    args=parser.parse_args()
    if args.tool=="test":selftest()
    else:
        items=json.loads(args.arguments)
        if not isinstance(items,list):parser.error("Expected JSON arguments array")
        print(json.dumps(TOOLS[args.tool](*items),ensure_ascii=False,allow_nan=False))
if __name__=="__main__":main()
