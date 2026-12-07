#!/usr/bin/env python3
"""Reproducible local performance smoke benchmarks. No competitor claims."""
import hashlib,json,pathlib,statistics,sys,tempfile,time,zipfile
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"skills/universal-intelligence-engine/scripts"))
import binary_report,archive_audit,binary_compare,source_report,investigate,project_report

def timed(fn,repeats=5):
    durations=[]
    for _ in range(repeats):
        start=time.perf_counter_ns()
        fn()
        durations.append((time.perf_counter_ns()-start)/1e6)
    return {"repeats":repeats,"median_ms":round(statistics.median(durations),3),
            "min_ms":round(min(durations),3),"max_ms":round(max(durations),3)}

def run():
    with tempfile.TemporaryDirectory() as folder:
        base=pathlib.Path(folder)
        sample=base/"sample.py"
        sample.write_text("def work(x):\n    return x + 1\n"*120)
        binary=base/"sample.bin"
        binary.write_bytes(b"\0asm\x01\0\0\0"+b"a"*131072)
        altered=base/"altered.bin"
        altered.write_bytes(b"\0asm\x01\0\0\0"+b"a"*131071+b"b")
        archive=base/"sample.zip"
        with zipfile.ZipFile(archive,"w") as z:
            for i in range(20):z.writestr(f"data/{i}.txt","text"*40)
        operations={
            "file_metadata":lambda:binary_report.inspect_file(binary),
            "archive_metadata":lambda:archive_audit.audit_archive(archive),
            "byte_compare":lambda:binary_compare.compare_files(binary,altered),
            "source_ast":lambda:source_report.report(sample),
            "unified_investigation":lambda:investigate.investigate(sample),
            "project_inventory":lambda:project_report.scan(base),
        }
        baseline={name:fn() for name,fn in operations.items()}
        timings={name:timed(fn) for name,fn in operations.items()}
        assert all(fn()==baseline[name] for name,fn in operations.items())
        return {"schema_version":1,"kind":"local_smoke_benchmark",
                "environment":{"python":sys.version.split()[0]},
                "fixture_sha256":hashlib.sha256(binary.read_bytes()).hexdigest(),
                "results":timings,
                "scope":"Synthetic fixtures only; timing excludes process startup and reports no competitor results"}

if __name__=="__main__":
    print(json.dumps(run(),indent=2,sort_keys=True))
