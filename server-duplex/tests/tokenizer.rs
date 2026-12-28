use server_duplex::tokenizer::Tokenizer;
use std::io::Write;
use std::path::Path;

const MODEL: &str = concat!(
    env!("CARGO_MANIFEST_DIR"),
    "/.cache/models/moshi-common/tokenizer_spm_32k_3.model"
);

/// The ids in `tokenizer_cases.json` come from Google's SentencePiece 0.2.3 on the same model file.
/// Empty text is left out: Google returns nothing, ours one space. The server never encodes it.
#[test]
fn matches_sentencepiece() {
    let path = std::env::var("DUPLEX_TOKENIZER").unwrap_or(MODEL.into());
    if !Path::new(&path).exists() {
        // Not `eprintln!`: cargo hides that when a test passes.
        let _ = writeln!(std::io::stderr(), "SKIPPED matches_sentencepiece: no {path}");
        return;
    }
    let t = Tokenizer::load(Path::new(&path)).unwrap();
    let cases: Vec<(String, Vec<u32>)> = serde_json::from_str(include_str!("tokenizer_cases.json")).unwrap();
    for (text, ids) in cases {
        assert_eq!(t.encode(&text), ids, "{text:?}");
    }
}
