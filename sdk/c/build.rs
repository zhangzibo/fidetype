// Give the shared library a stable name that programs record when they link it.
// Apple targets: install name @rpath/libfidetype_c.dylib, so a program finds the library through its rpath.
// Other Unix (ELF) targets: SONAME libfidetype_c.so (rustc sets none by default).
fn main() {
    println!("cargo:rerun-if-changed=build.rs");
    let vendor = std::env::var("CARGO_CFG_TARGET_VENDOR").unwrap_or_default();
    let family = std::env::var("CARGO_CFG_TARGET_FAMILY").unwrap_or_default();
    if vendor == "apple" {
        println!("cargo:rustc-cdylib-link-arg=-Wl,-install_name,@rpath/libfidetype_c.dylib");
    } else if family.split(',').any(|f| f == "unix") {
        println!("cargo:rustc-cdylib-link-arg=-Wl,-soname,libfidetype_c.so");
    }
}
