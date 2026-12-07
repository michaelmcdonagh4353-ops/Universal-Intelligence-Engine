import json, sys, statistics, math
from graphlib import TopologicalSorter

def physics(p,v,a,t):
    return dict(position=p+v*t+a*t*t/2,velocity=v+a*t)

def stats(x):
    return dict(mean=statistics.mean(x),median=statistics.median(x),variance=statistics.pvariance(x))

def terrain(w,h,s):
    if not 1<=w<=512 or not 1<=h<=512: raise ValueError("Invalid dimensions")
    return [[math.sin(x*s)*math.cos(y*s) for x in range(w)] for y in range(h)]

def order(g):
    return list(TopologicalSorter(g).static_order())

TOOLS={"032":physics,"047":terrain,"074":order,"091":stats}
if __name__=="__main__":
    print(json.dumps(TOOLS[sys.argv[1]](*json.loads(sys.argv[2]))))
