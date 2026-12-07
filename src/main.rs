use std::{env, fs::File, io::{self, Read}};

const REGISTRY: &str = include_str!("../registry/tools.json");

fn identify(data: &[u8]) -> &'static str {
    if data.starts_with(b"\x89PNG\r\n\x1a\n") {
        "PNG image"
    } else if data.starts_with(b"\xff\xd8\xff") {
        "JPEG image"
    } else if data.starts_with(b"%PDF-") {
        "PDF document"
    } else if data.starts_with(b"PK\x03\x04") {
        "ZIP-compatible archive"
    } else if data.starts_with(b"GIF87a") || data.starts_with(b"GIF89a") {
        "GIF image"
    } else if data.starts_with(b"\x00asm") {
        "WebAssembly module"
    } else if data.starts_with(b"SQLite format 3\x00") {
        "SQLite database"
    } else {
        "Unknown format"
    }
}

fn inspect(path: &str) -> io::Result<()> {
    let file = File::open(path)?;
    let mut data = Vec::new();
    file.take(64).read_to_end(&mut data)?;
    println!("{}", identify(&data));
    Ok(())
}

fn main() {
    let args: Vec<String> = env::args().collect();
    match args.get(1).map(String::as_str) {
        Some("list") => println!("{}", REGISTRY),
        Some("identify") => {
            match args.get(2) {
                Some(path) => {
                    if let Err(error) = inspect(path) {
                        eprintln!("File inspection failed: {error}");
                        std::process::exit(1);
                    }
                }
                None => {
                    eprintln!("Usage: uie identify FILE");
                    std::process::exit(2);
                }
            }
        }
        _ => println!("Universal Intelligence Engine\nCommands:\n  list\n  identify FILE"),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn png_signature() {
        assert_eq!(identify(b"\x89PNG\r\n\x1a\n"), "PNG image");
    }

    #[test]
    fn pdf_signature() {
        assert_eq!(identify(b"%PDF-1.7"), "PDF document");
    }

    #[test]
    fn zip_signature() {
        assert_eq!(identify(b"PK\x03\x04"), "ZIP-compatible archive");
    }

    #[test]
    fn unknown_signature() {
        assert_eq!(identify(b"unknown"), "Unknown format");
    }

    #[test]
    fn empty_input() {
        assert_eq!(identify(b""), "Unknown format");
    }
}
