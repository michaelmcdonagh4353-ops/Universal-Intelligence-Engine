#!/usr/bin/env python3
"""Read-only, bounded file-format investigation with source-backed evidence."""
import argparse
import hashlib
import json
import pathlib
import struct
import zipfile

MAX_FILE_BYTES = 1024 * 1024 * 1024
MAX_ZIP_ENTRIES = 20000
MACHINE_PE = {0x14c:"x86", 0x8664:"x86_64", 0x1c0:"ARM", 0xaa64:"ARM64"}
MACHINE_ELF = {3:"x86", 40:"ARM", 62:"x86_64", 183:"AArch64", 243:"RISC-V"}
MACHINE_MACHO = {7:"x86", 0x01000007:"x86_64", 12:"ARM", 0x0100000c:"ARM64"}

def bounded_file(path):
    target = pathlib.Path(path).expanduser().resolve(strict=True)
    if not target.is_file():
        raise ValueError("Expected a regular file")
    size = target.stat().st_size
    if size > MAX_FILE_BYTES:
        raise ValueError("File exceeds the 1 GiB inspection limit")
    return target, size

def file_digest(target):
    digest = hashlib.sha256()
    with target.open("rb") as stream:
        while True:
            chunk = stream.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()

def inspect_elf(header):
    if len(header) < 20:
        return {"format":"ELF", "valid_header":False, "reason":"Truncated ELF header"}
    elf_class = {1:"32-bit", 2:"64-bit"}.get(header[4])
    endian = {1:"little", 2:"big"}.get(header[5])
    if not elf_class or not endian:
        return {"format":"ELF", "valid_header":False, "reason":"Invalid ELF class or byte order"}
    machine = int.from_bytes(header[18:20], byteorder=endian)
    return {"format":"ELF", "valid_header":True, "bits":elf_class,
            "byte_order":endian, "machine":MACHINE_ELF.get(machine,hex(machine)),
            "machine_id":machine}

def inspect_pe(stream,size):
    if size < 64:
        return {"format":"PE candidate", "valid_header":False, "reason":"Truncated DOS header"}
    stream.seek(0x3c)
    offset = struct.unpack("<I",stream.read(4))[0]
    if offset < 64 or offset + 24 > size:
        return {"format":"PE candidate", "valid_header":False, "reason":"Invalid PE signature offset"}
    stream.seek(offset)
    data = stream.read(24)
    if data[:4] != b"PE\0\0":
        return {"format":"DOS executable or unknown MZ file", "valid_header":False,
                "reason":"PE signature not present"}
    machine,sections,_,_,_,optional_size,_ = struct.unpack("<HHIIIHH",data[4:])
    if sections > 96 or offset + 24 + optional_size > size:
        return {"format":"PE", "valid_header":False, "reason":"Invalid sections or optional-header size"}
    result = {"format":"PE", "valid_header":True,
              "machine":MACHINE_PE.get(machine,hex(machine)),
              "machine_id":machine, "section_count":sections,
              "optional_header_bytes":optional_size}
    if optional_size >= 2:
        magic = struct.unpack("<H",stream.read(2))[0]
        result["bitness"] = {0x10b:"PE32", 0x20b:"PE32+"}.get(magic, "unknown")
    return result

def inspect_macho(header):
    magic = header[:4]
    layouts = {
        bytes.fromhex("feedface"):("big",32),
        bytes.fromhex("cefaedfe"):("little",32),
        bytes.fromhex("feedfacf"):("big",64),
        bytes.fromhex("cffaedfe"):("little",64),
    }
    endian,bits = layouts[magic]
    if len(header) < 12:
        return {"format":"Mach-O", "valid_header":False, "reason":"Truncated header"}
    cpu = int.from_bytes(header[4:8],endian)
    return {"format":"Mach-O", "valid_header":True, "bits":bits,
            "byte_order":endian,"machine":MACHINE_MACHO.get(cpu,hex(cpu)),
            "machine_id":cpu}

def inspect_zip(target):
    with zipfile.ZipFile(target) as archive:
        infos = archive.infolist()
        if len(infos) > MAX_ZIP_ENTRIES:
            raise ValueError("ZIP contains too many entries")
        names = [i.filename for i in infos]
        android = "AndroidManifest.xml" in names and "classes.dex" in names
        wheel = any(name.endswith(".dist-info/WHEEL") for name in names)
        family = "APK" if android else ("Python wheel" if wheel else "ZIP")
        total_uncompressed = sum(i.file_size for i in infos)
        return {"format":family, "valid_header":True,
                "entry_count":len(infos), "declared_uncompressed_bytes":total_uncompressed,
                "encrypted_entries":sum(bool(i.flag_bits & 1) for i in infos),
                "contains_unsafe_names":any(
                    name.startswith(("/", "\\")) or ".." in pathlib.PurePosixPath(name).parts
                    for name in names),
                "note":"ZIP metadata only; no extraction or member execution"}

def inspect_file(path):
    target,size = bounded_file(path)
    with target.open("rb") as stream:
        header = stream.read(128)
        if header.startswith(b"\x7fELF"):
            details = inspect_elf(header)
        elif header.startswith(b"MZ"):
            details = inspect_pe(stream,size)
        elif header[:4] in (bytes.fromhex("feedface"),bytes.fromhex("cefaedfe"),
                            bytes.fromhex("feedfacf"),bytes.fromhex("cffaedfe")):
            details = inspect_macho(header)
        elif header.startswith(b"\0asm"):
            details = {"format":"WebAssembly","valid_header":len(header)>=8,
                       "version":int.from_bytes(header[4:8],"little") if len(header)>=8 else None}
        elif header.startswith((b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08")):
            try:
                details = inspect_zip(target)
            except (zipfile.BadZipFile, NotImplementedError, OSError, ValueError) as exc:
                details = {"format":"ZIP candidate","valid_header":False,"reason":str(exc)}
        elif header.startswith(b"%PDF-"):
            details = {"format":"PDF", "valid_header":True,
                       "note":"Magic header only; PDF content is not parsed"}
        else:
            details = {"format":"unknown", "valid_header":False}
    return {"schema_version":1, "source":{"filename":target.name,"size_bytes":size,
            "sha256":file_digest(target)},
            "analysis":details,
            "scope":"Local, read-only metadata inspection; not disassembly or executable validation"}


def inspect_sections(path):
    """Read-only, bounded PE section-header listing; no disassembly or execution."""
    result = inspect_file(path)
    analysis = result["analysis"]
    if analysis.get("format") != "PE" or not analysis.get("valid_header"):
        analysis["sections"] = []
        analysis["section_note"] = "PE section table only; other formats not parsed"
        return result
    source, size = bounded_file(path)
    with source.open("rb") as stream:
        stream.seek(0x3c)
        pe_offset = struct.unpack("<I", stream.read(4))[0]
        stream.seek(pe_offset + 4)
        coff = stream.read(20)
        if len(coff) != 20:
            raise ValueError("Truncated PE COFF header")
        _, count, _, _, _, optional_size, _ = struct.unpack("<HHIIIHH", coff)
        if count > 96:
            raise ValueError("PE section count exceeds limit")
        table = pe_offset + 24 + optional_size
        if table > size or table + count * 40 > size:
            analysis["sections"] = []
            analysis["section_note"] = "Section table is truncated or outside file bounds"
            return result
        stream.seek(table)
        entries = []
        for index in range(count):
            data = stream.read(40)
            if len(data) != 40:
                raise ValueError("Truncated PE section table")
            name, virtual_size, virtual_address, raw_size, raw_offset, _, _, _, _, flags = struct.unpack("<8sIIIIIIHHI", data)
            raw_name = name.split(b"\0", 1)[0].decode("ascii", errors="replace")
            entries.append({"index": index, "name": raw_name, "virtual_address": virtual_address,
                            "virtual_size": virtual_size, "raw_offset": raw_offset,
                            "raw_size": raw_size, "characteristics": hex(flags),
                            "raw_range_within_file": raw_size == 0 or (raw_offset <= size and raw_size <= size - raw_offset)})
        analysis["sections"] = entries
        analysis["section_note"] = "PE section headers only; not disassembly or validity proof"
    return result

def selftest():
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        root=pathlib.Path(tmp)
        elf=root/"test.elf"
        elf.write_bytes(b"\x7fELF"+bytes([2,1,1,0])+bytes(10)+struct.pack("<H",62)+bytes(44))
        info=inspect_file(str(elf))
        assert info["analysis"]["machine"]=="x86_64"
        assert info["analysis"]["bits"]=="64-bit"
        assert len(info["source"]["sha256"])==64
        pe=root/"test.exe"
        dos=bytearray(128)
        dos[:2]=b"MZ"
        struct.pack_into("<I",dos,0x3c,128)
        dos+=b"PE\0\0"+struct.pack("<HHIIIHH",0x8664,2,0,0,0,2,0)+struct.pack("<H",0x20b)
        pe.write_bytes(dos)
        result=inspect_file(str(pe))
        assert result["analysis"]["bitness"]=="PE32+"
        assert result["analysis"]["section_count"]==2
        wasm=root/"app.wasm"
        wasm.write_bytes(b"\0asm"+struct.pack("<I",1))
        assert inspect_file(str(wasm))["analysis"]["version"]==1
        mac=root/"macho"
        mac.write_bytes(bytes.fromhex("cffaedfe")+struct.pack("<I",0x0100000c)+bytes(24))
        assert inspect_file(str(mac))["analysis"]["machine"]=="ARM64"
        apk=root/"test.apk"
        with zipfile.ZipFile(apk,"w") as z:
            z.writestr("AndroidManifest.xml",b"data")
            z.writestr("classes.dex",b"data")
        assert inspect_file(str(apk))["analysis"]["format"]=="APK"
        bad=root/"bad.bin"
        bad.write_bytes(b"MZ")
        assert not inspect_file(str(bad))["analysis"]["valid_header"]
        assert inspect_file(str(bad))==inspect_file(str(bad))
    print("PASS: ELF/PE/Mach-O/WASM/ZIP/APK and malformed-header inspection")

def main():
    parser=argparse.ArgumentParser(description="Local read-only investigation report")
    parser.add_argument("path",nargs="?",help="File to inspect")
    parser.add_argument("--test",action="store_true")
    args=parser.parse_args()
    if args.test:
        selftest()
    elif args.path:
        print(json.dumps(inspect_file(args.path),indent=2,sort_keys=True))
    else:
        parser.error("Provide a file or --test")

if __name__ == "__main__":
    main()
