//! Write a two-frame, generated NTS stream in the current directory.
use fidetype::json::{Map, Value};
use fidetype::writer::{to_jsonl, WriterOptions};

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut options = WriterOptions::new("generated");
    options.vocab = Some(vec!["_".into(), "a".into()]);
    options.frame_period = Some(0.04);
    options.meta = Map::from_pairs([
        ("device.modality", Value::str("eeg")),
        ("decoder.causal", Value::Bool(true)),
        ("data.derived", Value::Bool(true)),
        ("language", Value::str("en")),
    ]);

    let stream = to_jsonl(options, |writer| {
        writer.frame_probs(0.0, &[0.25, 0.75])?;
        writer.frame_probs(0.04, &[0.75, 0.25])?;
        writer.segment_end(Some(0.04), Some("utterance"))
    })?;
    std::fs::write("first-rust.jsonl", stream)?;
    println!("Wrote first-rust.jsonl (2 frames).");
    Ok(())
}
