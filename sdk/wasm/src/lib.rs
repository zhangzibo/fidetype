//! A synchronous browser adapter for the public Rust file validator.
//! Only the module chooses the address and length of its transfer buffer.

use fidetype::checks::Level;
use fidetype::json::{dump_json, Map, Value};
use std::cell::RefCell;

thread_local! {
    static BUFFER: RefCell<Vec<u8>> = const { RefCell::new(Vec::new()) };
}

// These names form the private ABI used by index.mjs.
#[no_mangle]
pub extern "C" fn prepare_input(len: usize) -> *mut u8 {
    BUFFER.with_borrow_mut(|bytes| {
        bytes.clear();
        if bytes.try_reserve_exact(len).is_err() {
            return std::ptr::null_mut();
        }
        bytes.resize(len, 0);
        bytes.as_mut_ptr()
    })
}

fn report(bytes: &[u8], level: Level) -> Result<String, fidetype::Error> {
    let checked = fidetype::check_stream("input.jsonl", bytes, level)?;
    let result = Value::Obj(Map::from_pairs([
        ("ok", Value::Bool(checked.ok)),
        ("level_reached", checked.level.map_or(Value::Null, |l| Value::str(l.name()))),
        ("checks", Value::Arr(checked.results.iter().map(|c| c.to_value()).collect())),
    ]));
    dump_json(&result)
}

#[no_mangle]
pub extern "C" fn check_json_lines(level: u32) -> bool {
    BUFFER.with_borrow_mut(|bytes| {
        let checked = match level {
            0 => report(bytes, Level::Core),
            1 => report(bytes, Level::TrustReady),
            2 => report(bytes, Level::Provenance),
            _ => Err(fidetype::Error::value("Unknown validation level")),
        };
        match checked {
            Ok(json) => {
                *bytes = json.into_bytes();
                true
            }
            Err(error) => {
                *bytes = error.to_string().into_bytes();
                false
            }
        }
    })
}

#[no_mangle]
pub extern "C" fn output_ptr() -> *const u8 {
    BUFFER.with_borrow(|bytes| bytes.as_ptr())
}

#[no_mangle]
pub extern "C" fn output_len() -> usize {
    BUFFER.with_borrow(|bytes| bytes.len())
}
