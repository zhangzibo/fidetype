// Give the shared library a stable name that programs record when they link it.
// Linux and other ELF systems: SONAME libfidetype_c.so (rustc sets none by default).
// macOS: install name @rpath/libfidetype_c.dylib, so a program finds the library through its rpath.
fn main() {
    println!("cargo:rerun-if-changed=build.rs");
    let os = std::env::var("CARGO_CFG_TARGET_OS").unwrap_or_default();
    let family = std::env::var("CARGO_CFG_TARGET_FAMILY").unwrap_or_default();
    if os == "macos" || os == "ios" {
        println!("cargo:rustc-cdylib-link-arg=-Wl,-install_name,@rpath/libfidetype_c.dylib");
    } else if family.split(',').any(|f| f == "unix") {
        println!("cargo:rustc-cdylib-link-arg=-Wl,-soname,libfidetype_c.so");
    }
}
