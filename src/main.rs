mod byte_diff;
mod native_symbols;
use std::{env, fs::File, io::{self, Read}, path::PathBuf, process::Command};

const REGISTRY: &str = include_str!("../registry/tools.json");

fn identify(data: &[u8]) -> &'static str {
    if data.starts_with(b"\x89PNG\r\n\x1a\n") {
        "PNG image"
    } else if data.starts_with(b"\xff\xd8\xff") {
        "JPEG image"
    } else if data.starts_with(b"\x7fELF") {
        "ELF binary"
    } else if matches!(data.get(..4), Some([0xfe,0xed,0xfa,0xce] | [0xce,0xfa,0xed,0xfe] | [0xfe,0xed,0xfa,0xcf] | [0xcf,0xfa,0xed,0xfe])) {
        "Mach-O binary"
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

fn python_script(script_name: &str) -> io::Result<PathBuf> {
    let sibling = env::current_exe()?
        .parent()
        .map(|p| p.join(script_name));
    if let Some(ref candidate) = sibling {
        if candidate.is_file() {
            return Ok(candidate.to_owned());
        }
    }
    let root = PathBuf::from(env!("CARGO_MANIFEST_DIR"));
    let source = root.join("skills/universal-intelligence-engine/scripts").join(script_name);
    if env::current_exe()?.starts_with(root.join("target")) && source.is_file() {
        return Ok(source);
    }
    Err(io::Error::new(
        io::ErrorKind::NotFound,
        format!("{script_name} not found beside executable or in project checkout"),
    ))
}

fn run_python(command: &str, extra: &[String]) -> io::Result<()> {
    run_python_script("uie_tools.py", Some(command), extra)
}

fn run_python_script(script_name: &str, command: Option<&str>, extra: &[String]) -> io::Result<()> {
    let script = python_script(script_name)?;
    let selected = if cfg!(windows) { "python" } else { "python3" };
    let status = Command::new(selected)
        .arg(script)
        .args(command)
        .args(extra)
        .status()?;
    if !status.success() {
        return Err(io::Error::other(format!(
            "Python engineering command failed with status {status}"
        )));
    }
    Ok(())
}

fn main() {
    let args: Vec<String> = env::args().collect();
    match args.get(1).map(String::as_str) {
        Some("gameport") => {
            if let Err(error) = run_python_script("gameport.py", None, &args[2..]) {
                eprintln!("Game porting command failed: {error}"); std::process::exit(1);
            }
        }
        Some("desktop") if args.len() == 2 => {
            if let Err(error) = run_python_script("desktop.py", None, &[]) {
                eprintln!("Desktop failed: {error}"); std::process::exit(1);
            }
        }
        Some("byte-diff") => {
            if args.len() != 4 { eprintln!("Usage: uie byte-diff LEFT RIGHT"); std::process::exit(2); }
            let result = (|| {
                let a = File::open(&args[2])?;
                let b = File::open(&args[3])?;
                if !a.metadata()?.is_file() || !b.metadata()?.is_file() {
                    return Err(io::Error::other("Expected two regular files"));
                }
                byte_diff::compare(io::BufReader::new(a), io::BufReader::new(b))
            })();
            match result {
                Ok((count, first)) => println!("{{\"different_bytes\":{},\"first_offset\":{}}}", count,
                    first.map_or_else(|| "null".to_owned(), |n| n.to_string())),
                Err(error) => { eprintln!("Comparison failed: {error}"); std::process::exit(1); }
            }
        }
        Some("list") => println!("{}", REGISTRY),
        Some("status" | "test") => {
            let command = args[1].as_str();
            if let Err(error) = run_python(command, &[]) {
                eprintln!("Engineering command failed: {error}");
                std::process::exit(1);
            }
        }
        Some("toolbox") => {
            if args.len() < 3 {
                eprintln!("Usage: uie toolbox TOOL [JSON_ARGUMENT_ARRAY | -] [--workspace DIRECTORY]");
                std::process::exit(2);
            }
            if let Err(error) = run_python_script("toolbox.py", None, &args[2..]) {
                eprintln!("Toolbox command failed: {error}");
                std::process::exit(1);
            }
        }
        Some("dependencies") => {
            if args.len() != 3 { eprintln!("Usage: uie dependencies DIRECTORY"); std::process::exit(2); }
            if let Err(error) = run_python("dependencies", &args[2..3]) {
                eprintln!("Dependency inventory failed: {error}"); std::process::exit(1);
            }
        }
        Some("js-report") => {
            if args.len() != 3 { eprintln!("Usage: uie js-report DIRECTORY"); std::process::exit(2); }
            if let Err(error) = run_python("js-report", &args[2..3]) {
                eprintln!("JavaScript analysis failed: {error}"); std::process::exit(1);
            }
        }
        Some("scan-project") => {
            if args.len() != 3 { eprintln!("Usage: uie scan-project DIRECTORY"); std::process::exit(2); }
            if let Err(error) = run_python("scan-project", &args[2..3]) {
                eprintln!("Project scan failed: {error}"); std::process::exit(1);
            }
        }
        Some("project-report") => {
            if args.len() != 3 {
                eprintln!("Usage: uie project-report DIRECTORY");
                std::process::exit(2);
            }
            if let Err(error) = run_python("scan-project", &args[2..3]) {
                eprintln!("Project inventory failed: {error}");
                std::process::exit(1);
            }
        }
        Some("strings") => {
            if args.len() != 3 { eprintln!("Usage: uie strings FILE"); std::process::exit(2); }
            if let Err(error) = run_python("strings", &args[2..3]) {
                eprintln!("String inspection failed: {error}"); std::process::exit(1);
            }
        }
        Some("wasm-sections") => {
            if args.len() != 3 {
                eprintln!("Usage: uie wasm-sections MODULE");
                std::process::exit(2);
            }
            if let Err(error) = run_python("wasm-sections", &args[2..3]) {
                eprintln!("WebAssembly inspection failed: {error}");
                std::process::exit(1);
            }
        }
        Some("electron-report") => {
            if args.len() != 3 { eprintln!("Usage: uie electron-report DIRECTORY"); std::process::exit(2); }
            if let Err(error) = run_python("electron-report", &args[2..3]) {
                eprintln!("Electron inspection failed: {error}"); std::process::exit(1);
            }
        }
        Some("sections") => {
            if args.len() != 3 {
                eprintln!("Usage: uie sections PE_OR_ELF_FILE");
                std::process::exit(2);
            }
            if let Err(error) = run_python("sections", &args[2..3]) {
                eprintln!("Section inspection failed: {error}");
                std::process::exit(1);
            }
        }
        Some("investigate") => {
            if args.len() != 3 {
                eprintln!("Usage: uie investigate FILE");
                std::process::exit(2);
            }
            if let Err(error) = run_python("investigate", &args[2..3]) {
                eprintln!("Investigation failed: {error}");
                std::process::exit(1);
            }
        }
        Some("source-report") => {
            if args.len() != 3 {
                eprintln!("Usage: uie source-report PYTHON_FILE");
                std::process::exit(2);
            }
            if let Err(error) = run_python("source-report", &args[2..3]) {
                eprintln!("Source analysis failed: {error}");
                std::process::exit(1);
            }
        }
        Some("compare") => {
            if args.len() != 4 {
                eprintln!("Usage: uie compare LEFT RIGHT");
                std::process::exit(2);
            }
            if let Err(error) = run_python("compare", &args[2..4]) {
                eprintln!("Binary comparison failed: {error}");
                std::process::exit(1);
            }
        }
        Some("audit-archive") => {
            if args.len() != 3 {
                eprintln!("Usage: uie audit-archive ZIP_OR_APK");
                std::process::exit(2);
            }
            if let Err(error) = run_python("audit-archive", &args[2..3]) {
                eprintln!("Archive audit failed: {error}");
                std::process::exit(1);
            }
        }
        Some("native-symbols") => {
            if args.len() != 3 {
                eprintln!("Usage: uie native-symbols MACH_O_FILE");
                std::process::exit(2);
            }
            match native_symbols::inspect(std::path::Path::new(&args[2])) {
                Ok(report) => println!("{report}"),
                Err(error) => {
                    eprintln!("Native symbol inspection failed: {error}");
                    std::process::exit(1);
                }
            }
        }
        Some("report") => {
            if args.len() != 3 {
                eprintln!("Usage: uie report FILE");
                std::process::exit(2);
            }
            if let Err(error) = run_python("report", &args[2..3]) {
                eprintln!("Binary reporting failed: {error}");
                std::process::exit(1);
            }
        }
        Some("run") => {
            if args.len() != 4 {
                eprintln!("Usage: uie run TOOL_ID JSON_ARGUMENT_ARRAY");
                std::process::exit(2);
            }
            if let Err(error) = run_python("run", &args[2..4]) {
                eprintln!("Engineering command failed: {error}");
                std::process::exit(1);
            }
        },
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
        _ => println!("Universal Intelligence Engine\nCommands:\n  gameport list\n  desktop\n  byte-diff LEFT RIGHT\n  list\n  identify FILE\n  status\n  run TOOL_ID JSON_ARGUMENT_ARRAY\n  report FILE\n  native-symbols MACH_O_FILE\n  audit-archive ZIP_OR_APK\n  compare LEFT RIGHT\n  source-report PYTHON_FILE\n  investigate FILE\n  scan-project DIRECTORY\n  sections FILE\n  strings FILE\n  wasm-sections FILE\n  js-report PROJECT\n  electron-report PROJECT\n  dependencies PROJECT\n  toolbox TOOL [JSON_ARGUMENT_ARRAY | -]\n  test"),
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
    fn native_signatures() {
        assert_eq!(identify(b"\x7fELF"), "ELF binary");
        assert_eq!(identify(&[0xcf, 0xfa, 0xed, 0xfe]), "Mach-O binary");
        assert_eq!(identify(&[0xcf, 0xfa, 0xed]), "Unknown format");
    }

    #[test]
    fn empty_input() {
        assert_eq!(identify(b""), "Unknown format");
    }
}
