use std::{fs, process::Command, time::{SystemTime, UNIX_EPOCH}};

#[test]
fn native_symbols_reports_a_file_without_loading_it() {
    let stamp = SystemTime::now().duration_since(UNIX_EPOCH).unwrap().as_nanos();
    let path = std::env::temp_dir().join(format!("uie-native-symbols-{}-{stamp}.bin", std::process::id()));
    let mut file = [0u8; 32];
    file[0..4].copy_from_slice(b"\xcf\xfa\xed\xfe");
    file[4..8].copy_from_slice(&0x0100000cu32.to_le_bytes());
    file[12..16].copy_from_slice(&2u32.to_le_bytes());
    fs::write(&path, file).unwrap();
    let output = Command::new(env!("CARGO_BIN_EXE_uie"))
        .arg("native-symbols").arg(&path).output().unwrap();
    let retained = fs::read(&path).unwrap();
    fs::remove_file(&path).unwrap();
    assert_eq!(retained, file);
    assert!(output.status.success(), "{}", String::from_utf8_lossy(&output.stderr));
    let json = String::from_utf8(output.stdout).unwrap();
    assert!(json.contains("\"architecture\":\"arm64\""));
    assert!(json.contains("\"symbol_table_present\":false"));
}
