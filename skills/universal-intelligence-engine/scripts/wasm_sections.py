#!/usr/bin/env python3
"""Read-only WebAssembly section inventory. No module execution."""
import argparse
import hashlib
import json
import pathlib
import tempfile

NAMES={0:"custom",1:"type",2:"import",3:"function",4:"table",5:"memory",
       6:"global",7:"export",8:"start",9:"element",10:"code",11:"data",12:"data_count"}
MAX_BYTES=64*1024*1024
MAX_SECTIONS=10000

def uleb(data,offset,end):
    value=0
    for i in range(5):
        if offset>=end:raise ValueError("Truncated LEB128")
        byte=data[offset];offset+=1
        value|=(byte&127)<<(7*i)
        if byte&128==0:
            if value>0xffffffff:raise ValueError("LEB128 exceeds u32")
            return value,offset
    raise ValueError("LEB128 integer too long")

def text(data,offset,end):
    length,offset=uleb(data,offset,end)
    if length>end-offset:raise ValueError("Truncated UTF-8 name")
    return data[offset:offset+length].decode("utf-8"),offset+length

def section_report(path):
    p=pathlib.Path(path).expanduser().resolve(strict=True)
    if not p.is_file() or p.stat().st_size>MAX_BYTES:
        raise ValueError("Expected WebAssembly file no larger than 64 MiB")
    data=p.read_bytes()
    if len(data)<8 or data[:4]!=b"\0asm":
        raise ValueError("Not a WebAssembly binary")
    version=int.from_bytes(data[4:8],"little")
    if version!=1:raise ValueError("Only WebAssembly binary format version 1 supported")
    sections=[];offset=8;last_standard=0;nonstandard=0
    while offset<len(data):
        if len(sections)>=MAX_SECTIONS:raise ValueError("Too many sections")
        number=data[offset];offset+=1
        size,offset=uleb(data,offset,len(data))
        end=offset+size
        if end>len(data):raise ValueError("Section exceeds file bounds")
        if number not in NAMES:raise ValueError("Unknown section ID")
        name=NAMES[number]
        item={"id":number,"name":name,"offset":offset,"bytes":size}
        if number==0:
            custom_name,_=text(data,offset,end)
            item["custom_name"]=custom_name
        else:
            rank = (1,2,3,4,5,6,7,8,9,12,10,11).index(number) + 1
            if rank<=last_standard:
                nonstandard+=1
                item["order_warning"]="Repeated or out-of-order non-custom section"
            last_standard=rank
            if number in (1,2,3,4,5,6,7,9,10,11,12):
                item["declared_items"],_=uleb(data,offset,end)
        sections.append(item)
        offset=end
    return {"schema_version":1,
            "source":{"filename":p.name,"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()},
            "format":"WebAssembly", "version":version,"section_count":len(sections),
            "section_order_warnings":nonstandard,"sections":sections,
            "scope":"Section headers and counts only; code, imports and exports are not decoded"}

def selftest():
    def leb(x):
        output=[]
        while True:
            b=x&127;x>>=7
            output.append(b|(128 if x else 0))
            if not x:return bytes(output)
    with tempfile.TemporaryDirectory() as folder:
        path=pathlib.Path(folder)/"module.wasm"
        header=b"\0asm\x01\0\0\0"
        types=b"\x01"+leb(4)+b"\x01\x60\x00\x00"
        custom=b"\x00"+leb(5)+b"\x04note"
        path.write_bytes(header+custom+types)
        result=section_report(path)
        assert result["section_count"]==2
        assert result["sections"][0]["custom_name"]=="note"
        assert result["sections"][1]["declared_items"]==1
        assert result["section_order_warnings"]==0
        assert len(result["source"]["sha256"])==64
        assert section_report(path)==result
        path.write_bytes(header+b"\x01\x7f")
        try:section_report(path)
        except ValueError:pass
        else:raise AssertionError("Invalid section length accepted")
        path.write_bytes(header+b"\x01\x80\x80\x80\x80\x80\x00")
        try:section_report(path)
        except ValueError:pass
        else:raise AssertionError("Oversized LEB128 accepted")
    print("PASS: bounded WebAssembly section parsing and invalid-header rejection")

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("file",nargs="?")
    parser.add_argument("--test",action="store_true")
    args=parser.parse_args()
    if args.test:selftest()
    elif args.file:print(json.dumps(section_report(args.file),indent=2))
    else:parser.error("File or --test required")
