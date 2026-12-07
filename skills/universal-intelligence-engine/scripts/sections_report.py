#!/usr/bin/env python3
"""Constrained, non-executing PE and ELF section-table inspection."""
import argparse
import json
import pathlib
import struct
import tempfile

MAX_BYTES = 1024 * 1024 * 1024
MAX_SECTIONS = 4096
MAX_STRING_TABLE = 1024 * 1024

def within(offset, length, size):
    return (isinstance(offset, int) and isinstance(length, int)
            and offset >= 0 and length >= 0 and offset <= size
            and length <= size - offset)

def inspect_pe(stream, size):
    if size < 64:
        raise ValueError("Truncated DOS header")
    stream.seek(0x3c)
    offset = struct.unpack("<I", stream.read(4))[0]
    if not within(offset, 24, size):
        raise ValueError("Invalid PE header offset")
    stream.seek(offset)
    header = stream.read(24)
    if header[:4] != b"PE\0\0":
        raise ValueError("Missing PE signature")
    machine, count, _timestamp, _symbol_ptr, _symbols, optional_bytes, flags = struct.unpack(
        "<HHIIIHH", header[4:])
    if count > MAX_SECTIONS:
        raise ValueError("Too many PE sections")
    section_offset = offset + 24 + optional_bytes
    if not within(section_offset, count * 40, size):
        raise ValueError("PE section table outside file")
    sections = []
    stream.seek(section_offset)
    for index in range(count):
        header = stream.read(40)
        label = header[:8].split(b"\0", 1)[0].decode("ascii", errors="replace")
        virtual_size, virtual_address, raw_size, raw_offset = struct.unpack_from(
            "<IIII", header, 8)
        characteristics = struct.unpack_from("<I", header, 36)[0]
        if raw_size and not within(raw_offset, raw_size, size):
            raise ValueError("PE section data outside file")
        sections.append({
            "index": index,
            "name": label,
            "virtual_address": virtual_address,
            "virtual_size": virtual_size,
            "file_offset": raw_offset,
            "file_size": raw_size,
            "characteristics": f"0x{characteristics:08x}",
        })
    return {"format": "PE", "machine_id": machine, "sections": sections,
            "section_count": count,
            "note": "Section headers only, not instruction disassembly"}

def inspect_elf(stream, size):
    if size < 52:
        raise ValueError("Truncated ELF header")
    stream.seek(0)
    header = stream.read(64)
    if header[:4] != b"\x7fELF":
        raise ValueError("Invalid ELF magic")
    bitness, byteorder = header[4], header[5]
    if bitness not in (1, 2) or byteorder not in (1, 2):
        raise ValueError("Unknown ELF class or byte order")
    endian = "<" if byteorder == 1 else ">"
    if bitness == 1:
        shoff = struct.unpack_from(endian + "I", header, 32)[0]
        stride = struct.unpack_from(endian + "H", header, 46)[0]
        count = struct.unpack_from(endian + "H", header, 48)[0]
        string_index = struct.unpack_from(endian + "H", header, 50)[0]
        expected_stride = 40
    else:
        if size < 64:
            raise ValueError("Truncated ELF64 header")
        shoff = struct.unpack_from(endian + "Q", header, 40)[0]
        stride = struct.unpack_from(endian + "H", header, 58)[0]
        count = struct.unpack_from(endian + "H", header, 60)[0]
        string_index = struct.unpack_from(endian + "H", header, 62)[0]
        expected_stride = 64
    if shoff == 0 and count == 0:
        return {"format": "ELF", "bits": bitness * 32, "sections": [],
                "section_count": 0}
    if count == 0:
        raise ValueError("Extended ELF section numbering not supported")
    if not 0 < count <= MAX_SECTIONS or stride < expected_stride:
        raise ValueError("Invalid ELF section count or entry size")
    if not within(shoff, count * stride, size):
        raise ValueError("ELF section table outside file")
    rows = []
    for index in range(count):
        stream.seek(shoff + index * stride)
        row = stream.read(expected_stride)
        if bitness == 1:
            name, section_type, flags, address, raw_offset, raw_size = struct.unpack_from(
                endian + "IIIIII", row, 0)
        else:
            name, section_type, flags, address, raw_offset, raw_size = struct.unpack_from(
                endian + "IIQQQQ", row, 0)
        if section_type != 8 and raw_size and not within(raw_offset, raw_size, size):
            raise ValueError("ELF section contents outside file")
        rows.append({
            "index": index,
            "name_offset": name,
            "type": section_type,
            "flags": flags,
            "address": address,
            "file_offset": raw_offset,
            "file_size": raw_size,
        })
    strings = b""
    if string_index < len(rows):
        target = rows[string_index]
        length, offset = target["file_size"], target["file_offset"]
        if target["type"] == 3 and 0 < length <= MAX_STRING_TABLE and within(offset, length, size):
            stream.seek(offset)
            strings = stream.read(length)
    for item in rows:
        offset = item.pop("name_offset")
        item["name"] = ""
        if strings and offset < len(strings):
            item["name"] = strings[offset:offset + 128].split(b"\0", 1)[0].decode(
                "utf-8", errors="replace")
    return {"format": "ELF", "bits": bitness * 32,
            "byte_order": "little" if byteorder == 1 else "big",
            "sections": rows, "section_count": len(rows),
            "note": "Section headers only; does not parse symbols or execute code"}

def section_report(path):
    source = pathlib.Path(path).expanduser().resolve(strict=True)
    if not source.is_file():
        raise ValueError("Expected a regular file")
    size = source.stat().st_size
    if size > MAX_BYTES:
        raise ValueError("File exceeds 1 GiB")
    with source.open("rb") as stream:
        magic = stream.read(4)
        stream.seek(0)
        if magic.startswith(b"MZ"):
            result = inspect_pe(stream, size)
        elif magic == b"\x7fELF":
            result = inspect_elf(stream, size)
        else:
            raise ValueError("Section reports currently support PE or ELF files")
    return {"source": {"filename": source.name, "size_bytes": size},
            "analysis": result, "read_only": True}

def selftest():
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        pe = root / "example.exe"
        data = bytearray(256)
        data[:2] = b"MZ"
        struct.pack_into("<I", data, 0x3c, 64)
        data[64:68] = b"PE\0\0"
        struct.pack_into("<HHIIIHH", data, 68, 0x8664, 1, 0, 0, 0, 0, 0)
        data[88:96] = b".text\0\0\0"
        struct.pack_into("<IIII", data, 96, 16, 0x1000, 16, 128)
        pe.write_bytes(data)
        report = section_report(pe)
        assert report["analysis"]["sections"][0]["name"] == ".text"
        assert report["analysis"]["sections"][0]["file_size"] == 16
        elf = root / "example.elf"
        raw = bytearray(256)
        raw[:4] = b"\x7fELF"
        raw[4:6] = b"\x02\x01"
        struct.pack_into("<Q", raw, 40, 64)
        struct.pack_into("<HHH", raw, 58, 64, 2, 1)
        names = b"\0.text\0.shstrtab\0"
        raw[192:192+len(names)] = names
        struct.pack_into("<IIQQQQ", raw, 128, 7, 3, 0, 0, 192, len(names))
        elf.write_bytes(raw)
        report = section_report(elf)
        assert report["analysis"]["section_count"] == 2
        assert report["analysis"]["sections"][1]["name"] == ".shstrtab"
        invalid = root / "invalid.bin"
        invalid.write_bytes(b"hello")
        try:
            section_report(invalid)
        except ValueError:
            pass
        else:
            raise AssertionError("Accepted unsupported file")
    print("PASS: PE and ELF section parsing, header bounds and unsupported format")

def main():
    parser=argparse.ArgumentParser(description="Read-only executable section table inspection")
    parser.add_argument("file", nargs="?")
    parser.add_argument("--test", action="store_true")
    args=parser.parse_args()
    if args.test:
        selftest()
    elif args.file:
        print(json.dumps(section_report(args.file), indent=2, sort_keys=True))
    else:
        parser.error("Provide a file or --test")

if __name__ == "__main__":
    main()
