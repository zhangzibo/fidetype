//! The committed header include/fidetype.h must equal the cbindgen output for src/lib.rs.
//!
//! The test runs the `cbindgen` program. If cbindgen is not installed, the test prints a note
//! and passes, unless the environment variable FIDETYPE_REQUIRE_CBINDGEN is set (CI sets it).
//! Install the tested version: `cargo install cbindgen --version 0.27.0 --locked`.

use std::path::PathBuf;
use std::process::Command;

#[test]
fn header_is_up_to_date() {
    let root = PathBuf::from(env!("CARGO_MANIFEST_DIR"));
    let out_dir = root.join("target").join("header-check");
    std::fs::create_dir_all(&out_dir).unwrap();
    let generated = out_dir.join("fidetype.h");
    let status = Command::new("cbindgen")
        .current_dir(&root)
        .args(["--config", "cbindgen.toml", "--quiet", "--output"])
        .arg(&generated)
        .status();
    let status = match status {
        Ok(s) => s,
        Err(e) => {
            assert!(
                std::env::var_os("FIDETYPE_REQUIRE_CBINDGEN").is_none(),
                "cbindgen is required (FIDETYPE_REQUIRE_CBINDGEN is set) but did not run: {}",
                e
            );
            eprintln!("note: cbindgen not found ({}); header check skipped", e);
            return;
        }
    };
    assert!(status.success(), "cbindgen failed: {}", status);
    let norm = |p: &PathBuf| std::fs::read_to_string(p).unwrap().replace("\r\n", "\n");
    let want = norm(&generated);
    let have = norm(&root.join("include").join("fidetype.h"));
    assert!(
        want == have,
        "include/fidetype.h is stale. Regenerate it (in sdk/c): cbindgen --config cbindgen.toml --output include/fidetype.h"
    );
}
