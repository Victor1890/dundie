//! Reads voice files. Candle's own GGUF reader rejects their int32 tensor, so parse them here.
use anyhow::{bail, ensure, Context, Result};
use std::path::Path;

pub const CACHE_STREAMS: usize = 17;
pub const CACHE_STEPS: usize = 4;

pub struct Voice {
    /// One 4096-wide input embedding per prompt frame.
    pub embeddings: Vec<Vec<f32>>,
    /// Token cache after the voice prompt: `cache[step][stream]`.
    pub cache: [[i32; CACHE_STREAMS]; CACHE_STEPS],
}

struct Reader<'a>(&'a [u8], usize);

impl<'a> Reader<'a> {
    fn take(&mut self, n: usize) -> Result<&'a [u8]> {
        let end = self.1.checked_add(n).context("voice file: bad size")?;
        let s = self.0.get(self.1..end).context("voice file is truncated")?;
        self.1 = end;
        Ok(s)
    }
    fn u32(&mut self) -> Result<u32> {
        Ok(u32::from_le_bytes(self.take(4)?.try_into()?))
    }
    fn u64(&mut self) -> Result<usize> {
        Ok(u64::from_le_bytes(self.take(8)?.try_into()?) as usize)
    }
}

pub fn load_voice(path: &Path, width: usize) -> Result<Voice> {
    let bytes = std::fs::read(path)?;
    let mut r = Reader(&bytes, 0);
    ensure!(r.take(4)? == b"GGUF", "voice file is not GGUF");
    ensure!(r.u32()? == 3, "voice file: only GGUF v3 is supported");
    let tensors = r.u64()?;
    ensure!(r.u64()? == 0, "voice file: unexpected metadata");
    let mut infos = vec![];
    for _ in 0..tensors {
        let n = r.u64()?;
        let name = String::from_utf8(r.take(n)?.to_vec())?;
        let dims = r.u32()? as usize;
        ensure!(dims <= 4, "voice file: too many dimensions");
        let mut count = 1usize;
        for _ in 0..dims {
            count = count.checked_mul(r.u64()?).context("voice file: bad shape")?;
        }
        infos.push((name, count, r.u32()?, r.u64()?));
    }
    let base = r.1.next_multiple_of(32);
    let (mut embeddings, mut cache) = (vec![], None);
    for (name, count, kind, offset) in infos {
        let mut data = Reader(&bytes, base + offset);
        match (name.as_str(), kind) {
            ("voice.embeddings", 30) => {
                let raw = data.take(count * 2)?;
                let values: Vec<f32> = raw
                    .as_chunks()
                    .0
                    .iter()
                    .map(|b| half::bf16::from_le_bytes(*b).to_f32())
                    .collect();
                embeddings = values.chunks_exact(width).map(<[f32]>::to_vec).collect();
            }
            ("voice.cache", 26) => {
                ensure!(count == CACHE_STREAMS * CACHE_STEPS, "voice file: bad cache size");
                let mut c = [[0; CACHE_STREAMS]; CACHE_STEPS];
                for (i, b) in data.take(count * 4)?.as_chunks().0.iter().enumerate() {
                    c[i % CACHE_STEPS][i / CACHE_STEPS] = i32::from_le_bytes(*b);
                }
                cache = Some(c);
            }
            _ => bail!("voice file: unexpected tensor {name} of type {kind}"),
        }
    }
    ensure!(!embeddings.is_empty(), "voice file has no embeddings");
    Ok(Voice {
        embeddings,
        cache: cache.context("voice file has no token cache")?,
    })
}
