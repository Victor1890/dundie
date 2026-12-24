//! The part of SentencePiece this model needs: a unigram vocabulary, identity normalizer, byte fallback.
use anyhow::{bail, ensure, Context, Result};
use std::{collections::HashMap, path::Path};

const SPACE: &str = "\u{2581}";
const NORMAL: u64 = 1;
const BYTE: u64 = 6;

pub struct Tokenizer {
    pieces: Vec<String>,
    ids: HashMap<String, (u32, f32)>,
    bytes: Vec<u32>,
    longest: usize,
    unknown_score: f32,
}

fn varint(b: &[u8], i: &mut usize) -> Result<u64> {
    let mut v = 0;
    for shift in (0..64).step_by(7) {
        let x = *b.get(*i).context("tokenizer file is truncated")?;
        *i += 1;
        v |= u64::from(x & 127) << shift;
        if x < 128 {
            return Ok(v);
        }
    }
    bail!("tokenizer file: bad varint")
}

/// Calls `f(field, number, bytes)` for each protobuf field.
fn fields<'a>(b: &'a [u8], mut f: impl FnMut(u64, u64, &'a [u8]) -> Result<()>) -> Result<()> {
    let mut i = 0;
    while i < b.len() {
        let key = varint(b, &mut i)?;
        let (number, len) = match key & 7 {
            0 => (varint(b, &mut i)?, 0),
            1 => (0, 8),
            2 => (0, varint(b, &mut i)? as usize),
            5 => (0, 4),
            w => bail!("tokenizer file: wire type {w}"),
        };
        let end = i.checked_add(len).context("tokenizer file: bad length")?;
        f(
            key >> 3,
            number,
            b.get(i..end).context("tokenizer file is truncated")?,
        )?;
        i = end;
    }
    Ok(())
}

impl Tokenizer {
    pub fn load(path: &Path) -> Result<Self> {
        Self::parse(&std::fs::read(path).with_context(|| path.display().to_string())?)
    }

    fn parse(file: &[u8]) -> Result<Self> {
        let mut t = Self {
            pieces: vec![],
            ids: HashMap::new(),
            bytes: vec![],
            longest: 0,
            unknown_score: 0.0,
        };
        fields(file, |field, _, piece| {
            if field != 1 {
                return Ok(());
            }
            let (mut text, mut score, mut kind) = (String::new(), 0f32, NORMAL);
            fields(piece, |f, n, b| {
                match f {
                    1 => text = String::from_utf8(b.to_vec())?,
                    2 => score = f32::from_le_bytes(b.try_into()?),
                    3 => kind = n,
                    _ => {}
                }
                Ok(())
            })?;
            let id = t.pieces.len() as u32;
            match kind {
                NORMAL => {
                    t.longest = t.longest.max(text.len());
                    t.unknown_score = t.unknown_score.min(score);
                    t.ids.insert(text.clone(), (id, score));
                }
                BYTE => t.bytes.push(id),
                _ => {}
            }
            t.pieces.push(text);
            Ok(())
        })?;
        ensure!(t.bytes.len() == 256, "tokenizer file has no byte pieces");
        t.unknown_score -= 10.0; // same penalty as SentencePiece
        Ok(t)
    }

    /// Best-scoring split (Viterbi). Characters outside the vocabulary become byte pieces.
    pub fn encode(&self, text: &str) -> Vec<u32> {
        let text = format!("{SPACE}{}", text.replace(' ', SPACE));
        let mut best: Vec<Option<(f32, usize, Option<u32>)>> = vec![None; text.len() + 1];
        best[0] = Some((0.0, 0, None));
        for (start, ch) in text.char_indices() {
            let Some((score, ..)) = best[start] else { continue };
            let mut offer = |end: usize, s: f32, id: Option<u32>| {
                if best[end].is_none_or(|(old, ..)| s > old) {
                    best[end] = Some((s, start, id));
                }
            };
            for end in start + 1..=text.len().min(start + self.longest) {
                if !text.is_char_boundary(end) {
                    continue;
                }
                if let Some(&(id, s)) = self.ids.get(&text[start..end]) {
                    offer(end, score + s, Some(id));
                }
            }
            if !self.ids.contains_key(ch.encode_utf8(&mut [0; 4])) {
                offer(start + ch.len_utf8(), score + self.unknown_score, None);
            }
        }
        let (mut out, mut end) = (vec![], text.len());
        while end > 0 {
            let (_, start, id) = best[end].expect("every character has a fallback");
            match id {
                Some(id) => out.push(id),
                None => out.extend(
                    text.as_bytes()[start..end]
                        .iter()
                        .rev()
                        .map(|&b| self.bytes[b as usize]),
                ),
            }
            end = start;
        }
        out.reverse();
        out
    }

    pub fn piece(&self, id: u32) -> String {
        self.pieces
            .get(id as usize)
            .map(|p| p.replace(SPACE, " "))
            .unwrap_or_default()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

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
}
