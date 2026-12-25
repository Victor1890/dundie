use server_duplex::tokenizer::Tokenizer;
use std::path::Path;

/// Reference ids come from Google's `spm_encode` on the same model file.
#[test]
fn matches_sentencepiece() {
    let Ok(path) = std::env::var("DUPLEX_TOKENIZER") else {
        eprintln!("skipped: set DUPLEX_TOKENIZER to tokenizer_spm_32k_3.model");
        return;
    };
    let t = Tokenizer::load(Path::new(&path)).unwrap();
    let reference = std::env::var("DUPLEX_TOKENIZER_CASES").expect("file of `text<TAB>ids` lines");
    for line in std::fs::read_to_string(reference).unwrap().lines() {
        let (text, ids) = line.split_once('\t').unwrap();
        let want: Vec<u32> = ids.split(' ').map(|i| i.parse().unwrap()).collect();
        assert_eq!(t.encode(text), want, "{text}");
    }
}
