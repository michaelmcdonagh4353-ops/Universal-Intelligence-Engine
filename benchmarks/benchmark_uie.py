#!/usr/bin/env python3
"""Reproducible local UIE analysis smoke benchmark; not a competitor comparison."""
import argparse, json, pathlib, statistics, sys, tempfile, time, zipfile

ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"skills"/"universal-intelligence-engine"/"scripts"))
import binary_report, archive_audit, binary_compare, source_report, investigate, project_report

def run(repetitions=3):
    if not isinstance(repetitions,int) or not 1<=repetitions<=100:
        raise ValueError("Repetitions must be 1–100")
    with tempfile.TemporaryDirectory() as tmp:
        folder=pathlib.Path(tmp)
        script=folder/"module.py"
        script.write_text("def area(r):\n    return 3.14*r*r\n"*1000,encoding="utf-8")
        archive=folder/"package.zip"
        with zipfile.ZipFile(archive,"w",compression=zipfile.ZIP_DEFLATED) as z:
            for i in range(40):
                z.writestr("files/%03d.txt"%i,"data"*200)
        script2=folder/"module2.py"
        script2.write_bytes(script.read_bytes()+b"\n# changed\n")
        cases={
            "binary_metadata":lambda:binary_report.inspect_file(script),
            "archive_audit":lambda:archive_audit.audit_archive(archive),
            "byte_comparison":lambda:binary_compare.compare_files(script,script2),
            "python_ast":lambda:source_report.report(script),
            "unified_investigation":lambda:investigate.investigate(script),
            "project_inventory":lambda:project_report.scan(folder)
        }
        timings={}
        for name,action in cases.items():
            samples=[]
            for _ in range(repetitions):
                started=time.perf_counter()
                result=action()
                samples.append((time.perf_counter()-started)*1000)
                if not isinstance(result,dict):
                    raise AssertionError("Expected structured report")
            timings[name]={"median_ms":round(statistics.median(samples),3),
                           "min_ms":round(min(samples),3),
                           "max_ms":round(max(samples),3)}
        if source_report.report(script)["metrics"]["functions"]!=1000:
            raise AssertionError("Incorrect AST function count")
        if archive_audit.audit_archive(archive)["entry_count"]!=40:
            raise AssertionError("Incorrect ZIP entry count")
        if binary_compare.compare_files(script,script2)["identical"]:
            raise AssertionError("Changed files reported identical")
        return {"benchmark":"uie-local-analysis","repetitions":repetitions,
                "python":sys.version.split()[0],"cases":timings,
                "limitations":"Local synthetic fixtures only. Not comparative, and no claim of superiority."}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--repetitions",type=int,default=3)
    args=parser.parse_args()
    print(json.dumps(run(args.repetitions),indent=2,sort_keys=True))

if __name__=="__main__":
    main()
