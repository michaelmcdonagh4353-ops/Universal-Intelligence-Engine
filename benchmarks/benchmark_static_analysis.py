#!/usr/bin/env python3
"""Reproducible local throughput benchmark for the read-only investigation toolkit."""
import argparse
import json
import pathlib
import statistics
import tempfile
import time
import zipfile
import sys

SCRIPTS = pathlib.Path(__file__).resolve().parent.parent / "skills" / "universal-intelligence-engine" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import investigate
import project_report

def benchmark(rounds=8):
    if not 2 <= rounds <= 50:
        raise ValueError("rounds must be between 2 and 50")
    with tempfile.TemporaryDirectory() as directory:
        root=pathlib.Path(directory)
        (root/"module.py").write_text("def square(x):\n    return x*x\n",encoding="utf-8")
        (root/"more.py").write_text("def plus(a,b):\n    return a+b\n",encoding="utf-8")
        with zipfile.ZipFile(root/"assets.zip","w") as archive:
            archive.writestr("readme.txt","hello world")
        cases={
            "investigate_python":lambda:investigate.investigate(str(root/"module.py")),
            "investigate_zip":lambda:investigate.investigate(str(root/"assets.zip")),
            "scan_project":lambda:project_report.scan(str(root)),
        }
        summary={}
        for name,function in cases.items():
            expected=function()
            samples=[]
            for _ in range(rounds):
                start=time.perf_counter_ns()
                result=function()
                samples.append((time.perf_counter_ns()-start)/1e6)
                if result!=expected:
                    raise AssertionError("Nondeterministic output for "+name)
            summary[name]={"rounds":rounds,
                           "median_milliseconds":round(statistics.median(samples),4),
                           "min_milliseconds":round(min(samples),4)}
        return {"schema_version":1,"benchmark":"UIE local read-only fixture smoke benchmark",
                "results":summary,
                "limitations":"Results are specific to this host and these small fixtures. No competitor was measured."}

def selftest():
    data=benchmark(2)
    assert set(data["results"])=={"investigate_python","investigate_zip","scan_project"}
    assert all(item["rounds"]==2 and item["median_milliseconds"]>=0 for item in data["results"].values())
    print("PASS: repeatable local benchmark fixtures")

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--rounds",type=int,default=8)
    parser.add_argument("--test",action="store_true")
    args=parser.parse_args()
    if args.test:selftest()
    else:print(json.dumps(benchmark(args.rounds),indent=2))
