//! Read-only Mach-O symbol inventory. Does not load or execute the input.
use std::{
    fmt::Write as _,
    fs::{self, File},
    io::{self, Read},
    path::Path,
};

const MAX_BYTES: u64 = 128 * 1024 * 1024;
const MAX_SLICES: usize = 16;
const MAX_COMMANDS: usize = 4096;
const MAX_SYMBOLS: usize = 1_000;
const MAX_NAME_BYTES: usize = 256;

fn invalid(message: &'static str) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, message)
}

fn region(data: &[u8], offset: usize, length: usize) -> io::Result<&[u8]> {
    let end = offset.checked_add(length).ok_or_else(|| invalid("Invalid file range"))?;
    data.get(offset..end).ok_or_else(|| invalid("Truncated or out-of-bounds file range"))
}

#[derive(Clone, Copy)]
enum Order {
    Little,
    Big,
}

impl Order {
    fn u32(self, data: &[u8], offset: usize) -> io::Result<u32> {
        let bytes = region(data, offset, 4)?.try_into().map_err(|_| invalid("Truncated integer"))?;
        Ok(match self {
            Self::Little => u32::from_le_bytes(bytes),
            Self::Big => u32::from_be_bytes(bytes),
        })
    }

    fn u64(self, data: &[u8], offset: usize) -> io::Result<u64> {
        let bytes = region(data, offset, 8)?.try_into().map_err(|_| invalid("Truncated integer"))?;
        Ok(match self {
            Self::Little => u64::from_le_bytes(bytes),
            Self::Big => u64::from_be_bytes(bytes),
        })
    }
}

struct Symbol {
    name: String,
    kind: &'static str,
    external: bool,
}

struct Slice {
    architecture: &'static str,
    cpu_type: u32,
    bits: u8,
    file_type: u32,
    symbol_table: bool,
    declared: usize,
    skipped: usize,
    symbols: Vec<Symbol>,
}

fn thin(data: &[u8]) -> io::Result<Slice> {
    let (order, bits, header_size, symbol_size) = match region(data, 0, 4)? {
        b"\xce\xfa\xed\xfe" => (Order::Little, 32, 28, 12),
        b"\xcf\xfa\xed\xfe" => (Order::Little, 64, 32, 16),
        b"\xfe\xed\xfa\xce" => (Order::Big, 32, 28, 12),
        b"\xfe\xed\xfa\xcf" => (Order::Big, 64, 32, 16),
        _ => return Err(invalid("Expected a Mach-O executable, library, or object file")),
    };
    let header = region(data, 0, header_size)?;
    let cpu_type = order.u32(header, 4)?;
    let commands = order.u32(header, 16)? as usize;
    if commands > MAX_COMMANDS {
        return Err(invalid("Too many Mach-O load commands"));
    }
    let table = region(data, header_size, order.u32(header, 20)? as usize)?;
    let mut row = Slice {
        architecture: match cpu_type {
            7 => "x86",
            0x01000007 => "x86_64",
            12 => "arm",
            0x0100000c => "arm64",
            18 => "powerpc",
            0x01000012 => "powerpc64",
            _ => "unknown",
        },
        cpu_type,
        bits,
        file_type: order.u32(header, 12)?,
        symbol_table: false,
        declared: 0,
        skipped: 0,
        symbols: Vec::new(),
    };
    let mut offset = 0;
    for _ in 0..commands {
        let kind = order.u32(table, offset)?;
        let length = order.u32(table, offset + 4)? as usize;
        let alignment = if bits == 64 { 8 } else { 4 };
        if length < 8 || length % alignment != 0 {
            return Err(invalid("Invalid Mach-O load command size"));
        }
        let command = region(table, offset, length)?;
        offset += command.len();
        if kind != 2 {
            continue;
        }
        if row.symbol_table || length != 24 {
            return Err(invalid("Invalid or duplicate Mach-O symbol table command"));
        }
        row.symbol_table = true;
        row.declared = order.u32(command, 12)? as usize;
        let symbol_bytes = row.declared.checked_mul(symbol_size).ok_or_else(|| invalid("Symbol table is too large"))?;
        let symbols = region(data, order.u32(command, 8)? as usize, symbol_bytes)?;
        let names = region(data, order.u32(command, 16)? as usize, order.u32(command, 20)? as usize)?;
        for entry in symbols.chunks_exact(symbol_size).take(MAX_SYMBOLS) {
            let start = order.u32(entry, 0)? as usize;
            let symbol_type = entry[4];
            if start == 0 || start >= names.len() || symbol_type & 0xe0 != 0 {
                row.skipped += 1;
                continue;
            }
            // Read only a bounded prefix of each candidate name.
            let limit = names.len().min(start + MAX_NAME_BYTES + 1);
            let candidate = &names[start..limit];
            let Some(end) = candidate.iter().position(|&byte| byte == 0) else {
                row.skipped += 1;
                continue;
            };
            if end == 0 {
                row.skipped += 1;
                continue;
            }
            row.symbols.push(Symbol {
                name: String::from_utf8_lossy(&candidate[..end]).into_owned(),
                kind: match symbol_type & 0x0e {
                    0 => "undefined",
                    2 => "absolute",
                    0x0a => "indirect",
                    0x0c => "prebound-undefined",
                    0x0e => "defined",
                    _ => "other",
                },
                external: symbol_type & 1 != 0,
            });
        }
    }
    if offset != table.len() {
        return Err(invalid("Mach-O load commands do not match the header"));
    }
    Ok(row)
}

fn slices(data: &[u8]) -> io::Result<Vec<Slice>> {
    let (order, wide) = match region(data, 0, 4)? {
        b"\xca\xfe\xba\xbe" => (Order::Big, false),
        b"\xca\xfe\xba\xbf" => (Order::Big, true),
        b"\xbe\xba\xfe\xca" => (Order::Little, false),
        b"\xbf\xba\xfe\xca" => (Order::Little, true),
        _ => return Ok(vec![thin(data)?]),
    };
    let count = order.u32(data, 4)? as usize;
    if !(1..=MAX_SLICES).contains(&count) {
        return Err(invalid("Invalid or excessive universal Mach-O slice count"));
    }
    let stride = if wide { 32 } else { 20 };
    let table = region(data, 8, count * stride)?;
    let mut result = Vec::with_capacity(count);
    let mut ranges = Vec::with_capacity(count);
    for row in table.chunks_exact(stride) {
        let (start, length) = if wide {
            (order.u64(row, 8)?, order.u64(row, 16)?)
        } else {
            (u64::from(order.u32(row, 8)?), u64::from(order.u32(row, 12)?))
        };
        let start = usize::try_from(start).map_err(|_| invalid("Universal slice offset is too large"))?;
        let length = usize::try_from(length).map_err(|_| invalid("Universal slice size is too large"))?;
        let bytes = region(data, start, length)?;
        let end = start + bytes.len();
        if start < 8 + table.len() || ranges.iter().any(|&(a, b)| start < b && a < end) {
            return Err(invalid("Overlapping universal Mach-O slices"));
        }
        ranges.push((start, end));
        let report = thin(bytes)?;
        if report.cpu_type != order.u32(row, 0)? {
            return Err(invalid("Universal Mach-O CPU type does not match its slice"));
        }
        result.push(report);
    }
    Ok(result)
}

fn json_string(output: &mut String, text: &str) {
    output.push('"');
    for ch in text.chars() {
        match ch {
            '"' => output.push_str("\\\""),
            '\\' => output.push_str("\\\\"),
            c if c <= '\u{1f}' => write!(output, "\\u{:04x}", u32::from(c)).unwrap(),
            c => output.push(c),
        }
    }
    output.push('"');
}

fn report(data: &[u8], filename: &str) -> io::Result<String> {
    let images = slices(data)?;
    let mut output = String::new();
    output.push_str("{\"schema_version\":1,\"format\":\"Mach-O\",\"filename\":");
    json_string(&mut output, filename);
    write!(output, ",\"bytes\":{},\"read_only\":true,\"slices\":[", data.len()).unwrap();
    for (i, image) in images.iter().enumerate() {
        if i != 0 { output.push(','); }
        write!(
            output,
            "{{\"architecture\":\"{}\",\"cpu_type\":{},\"bits\":{},\"file_type_code\":{},\"symbol_table_present\":{},\"declared_symbols\":{},\"skipped_in_sample\":{},\"truncated\":{},\"symbols\":[",
            image.architecture, image.cpu_type, image.bits, image.file_type, image.symbol_table,
            image.declared, image.skipped, image.declared > MAX_SYMBOLS,
        ).unwrap();
        for (j, symbol) in image.symbols.iter().enumerate() {
            if j != 0 { output.push(','); }
            output.push_str("{\"name\":");
            json_string(&mut output, &symbol.name);
            write!(output, ",\"kind\":\"{}\",\"external\":{}}}", symbol.kind, symbol.external).unwrap();
        }
        output.push_str("]}");
    }
    output.push_str("],\"scope\":\"Stored symbol names only; not source recovery or code execution\"}");
    Ok(output)
}

pub fn inspect(path: &Path) -> io::Result<String> {
    let info = fs::metadata(path)?;
    if !info.is_file() || info.len() > MAX_BYTES {
        return Err(invalid("Expected a regular file no larger than 128 MiB"));
    }
    let file = File::open(path)?;
    if !file.metadata()?.is_file() {
        return Err(invalid("Expected a regular file"));
    }
    let mut data = Vec::new();
    file.take(MAX_BYTES + 1).read_to_end(&mut data)?;
    if data.len() as u64 > MAX_BYTES {
        return Err(invalid("Input exceeds 128 MiB"));
    }
    let name = path.file_name().map(|part| part.to_string_lossy()).unwrap_or_default();
    report(&data, &name)
}

#[cfg(test)]
mod tests {
    use super::*;
    const CPU_ARM64: u32 = 0x0100000c;

    fn put(data: &mut [u8], offset: usize, value: u32) {
        data[offset..offset + 4].copy_from_slice(&value.to_le_bytes());
    }

    fn minimal() -> Vec<u8> {
        let mut data = vec![0; 56 + 32];
        data[..4].copy_from_slice(b"\xcf\xfa\xed\xfe");
        for (offset, value) in [
            (4, CPU_ARM64), (12, 2), (16, 1), (20, 24), (32, 2), (36, 24),
            (40, 56), (44, 2), (48, 88), (56, 1), (72, 8),
        ] {
            put(&mut data, offset, value);
        }
        data[60] = 0x0f;
        data[76] = 1;
        let names = b"\0_hello\0_world\0";
        put(&mut data, 52, names.len() as u32);
        data.extend_from_slice(names);
        data
    }

    #[test]
    fn reads_names_and_classifies_them() {
        let data = minimal();
        let image = thin(&data).unwrap();
        assert_eq!(image.architecture, "arm64");
        assert_eq!(image.symbols[0].name, "_hello");
        assert_eq!(image.symbols[0].kind, "defined");
        assert_eq!(image.symbols[1].name, "_world");
        assert_eq!(image.symbols[1].kind, "undefined");
        assert!(report(&data, "sample\n\"").unwrap().contains("sample\\u000a\\\""));
    }

    #[test]
    fn reads_universal_header() {
        let data = minimal();
        let mut fat = vec![0; 32];
        fat[0..4].copy_from_slice(b"\xca\xfe\xba\xbe");
        fat[4..8].copy_from_slice(&1u32.to_be_bytes());
        fat[8..12].copy_from_slice(&CPU_ARM64.to_be_bytes());
        fat[16..20].copy_from_slice(&32u32.to_be_bytes());
        fat[20..24].copy_from_slice(&(data.len() as u32).to_be_bytes());
        fat.extend_from_slice(&data);
        assert_eq!(slices(&fat).unwrap()[0].symbols.len(), 2);
    }

    #[test]
    fn handles_stripped_and_empty_tables() {
        let mut data = minimal();
        put(&mut data, 16, 0);
        put(&mut data, 20, 0);
        let stripped = thin(&data).unwrap();
        assert!(!stripped.symbol_table);
        assert!(stripped.symbols.is_empty());
    }

    #[test]
    fn rejects_truncation_and_bounds_errors() {
        let data = minimal();
        for end in 0..data.len() {
            assert!(slices(&data[..end]).is_err(), "unexpectedly accepted length {end}");
        }
        let mut malformed = data.clone();
        put(&mut malformed, 52, u32::MAX);
        assert!(slices(&malformed).is_err());
    }
}
