//! PersonaPlex 7B on Candle: main transformer, depth transformer, and the per-frame token schedule.
//! Schedule and ring rules follow moshi.cpp, but keep the prompt and never overwrite the learner's audio.
use crate::gguf::{load_voice, CACHE_STEPS, CACHE_STREAMS};
use crate::server::{Engine, FRAME_SAMPLES};
use crate::tokenizer::Tokenizer;
use anyhow::{bail, ensure, Context, Result};
use candle_core::quantized::{gguf_file, GgmlDType, QTensor};
use candle_core::{DType, Device, StreamTensor, Tensor};
use candle_nn::ops::{rms_norm, softmax_last_dim, swiglu};
use candle_nn::rotary_emb::rope_i;
use candle_transformers::models::mimi::encodec::Encodec;
use rand::{rngs::StdRng, Rng, SeedableRng};
use std::path::{Path, PathBuf};
use std::{fs::File, io::BufReader};

/// The model's folder, named after its Hugging Face repo.
pub const MODEL: &str = "personaplex-7b-v1-q4_k-GGUF";
/// Temperature and top-k.
pub const TEXT_SAMPLING: (f32, usize) = (0.7, 25);
pub const AUDIO_SAMPLING: (f32, usize) = (0.8, 250);
const WIDTH: usize = 4096;
const LAYERS: usize = 32;
const HEADS: usize = 32;
const DEPTH_WIDTH: usize = 1024;
const DEPTH_LAYERS: usize = 6;
const DEPTH_HEADS: usize = 16;
/// Codebooks per voice. The weights can generate 16, but only Eimy's own 8 are ever used.
const CODEBOOKS: usize = 8;
/// Frames of the call the model remembers: 60 s. The voice and prompt come on top.
const CONTEXT: usize = 750;
const NORM_EPS: f32 = 1e-8;
const TEXT_START: i32 = 32000;
const AUDIO_START: i32 = 2048;
const TEXT_PAD: u32 = 3; // the highest token that is not a word: unknown, start, end, pad
/// Frames each stream lags: text, Eimy's 8 codebooks, the learner's 8 codebooks.
const DELAYS: [usize; CACHE_STREAMS] = [0, 0, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1];
/// Tokens of a silent frame: text pad, silence for Eimy, a sine tone for the learner.
const SILENT_FRAME: [i32; CACHE_STREAMS] = [
    3, 948, 243, 1178, 546, 1736, 1030, 1978, 2008, 430, 1268, 381, 1611, 1095, 1495, 56, 472,
];
const PROMPT_SILENCE_FRAMES: usize = 6;

/// Where frame `offset` goes in a ring of `capacity` whose first `pinned` slots never change.
pub fn ring_slot(offset: usize, capacity: usize, pinned: usize) -> usize {
    if offset < capacity {
        offset
    } else {
        pinned + (offset - capacity) % (capacity - pinned)
    }
}

/// Text tokens to show. The rest mean the model is silent.
pub fn is_word(token: i32) -> bool {
    token > TEXT_PAD as i32
}

/// Frames between moves of the prompt: 40 s.
pub const PROMPT_MOVE_FRAMES: usize = 500;

/// How far the prompt has moved forward in time by frame `offset`. It stays behind the oldest frame of
/// the call still in the ring. Left at the start, it gets too far away and the model breaks down about
/// 4,000 frames into a call.
pub fn prompt_shift(offset: usize, capacity: usize) -> usize {
    offset.saturating_sub(capacity) / PROMPT_MOVE_FRAMES * PROMPT_MOVE_FRAMES
}

/// Rotary tables of `rows` keys, all at `position`. Rotations add up, so this also moves keys that are
/// already rotated forward by `position` frames.
pub fn rope_at(position: usize, rows: usize, head: usize, device: &Device) -> Result<(Tensor, Tensor)> {
    let half = head / 2;
    let angle = |i: usize| position as f32 / 10000f32.powf(i as f32 / half as f32);
    let table = |f: fn(f32) -> f32| {
        let row: Vec<f32> = (0..half).map(|i| f(angle(i))).collect();
        Tensor::from_vec(row.repeat(rows), (rows, half), device)
    };
    Ok((table(f32::cos)?, table(f32::sin)?))
}

struct Weights {
    content: gguf_file::Content,
    file: BufReader<File>,
    device: Device,
}

impl Weights {
    fn open(path: &Path, device: &Device) -> Result<Self> {
        let mut file = BufReader::new(File::open(path).with_context(|| path.display().to_string())?);
        Ok(Self {
            content: gguf_file::Content::read(&mut file)?,
            file,
            device: device.clone(),
        })
    }
    fn q(&mut self, name: &str) -> Result<QTensor> {
        let name = format!("lm.{name}.weight");
        self.content
            .tensor(&mut self.file, &name, &self.device)
            .with_context(|| name)
    }
    fn norm(&mut self, name: &str) -> Result<Tensor> {
        let t = self
            .content
            .tensor(&mut self.file, &format!("lm.{name}.alpha"), &self.device)?;
        Ok(t.dequantize(&self.device)?.flatten_all()?)
    }
    fn embedding(&mut self, name: &str) -> Result<Embedding> {
        let t = self
            .content
            .tensor(&mut self.file, &format!("lm.{name}.weight"), &Device::Cpu)?;
        ensure!(t.dtype() == GgmlDType::Q4_0, "{name}: expected q4_0");
        Ok(Embedding {
            width: t.shape().dims2()?.1,
            rows: t.data()?.into_owned(),
        })
    }
}

/// Embedding table kept in RAM as q4_0. Only a few rows are read per frame, so this saves GPU memory.
pub struct Embedding {
    pub rows: Vec<u8>,
    pub width: usize,
}

impl Embedding {
    pub fn add_row(&self, row: i32, out: &mut [f32]) {
        if row < 0 {
            return; // "no token": contributes nothing
        }
        let stride = self.width / 32 * 18;
        let row = &self.rows[row as usize * stride..][..stride];
        for (block, out) in row.as_chunks::<18>().0.iter().zip(out.as_chunks_mut::<32>().0) {
            let scale = half::f16::from_le_bytes([block[0], block[1]]).to_f32();
            for (i, b) in block[2..].iter().enumerate() {
                out[i] += (f32::from(b & 15) - 8.0) * scale;
                out[i + 16] += (f32::from(b >> 4) - 8.0) * scale;
            }
        }
    }
}

/// Keys and values of past frames, half precision, written in place.
pub struct Cache {
    pub k: Tensor,
    pub v: Tensor,
}

impl Cache {
    pub fn new(heads: usize, slots: usize, head: usize, dev: &Device) -> Result<Self> {
        let new = || Tensor::zeros((1, heads, slots, head), DType::F16, dev);
        Ok(Self { k: new()?, v: new()? })
    }
}

/// Weights of one layer for one position in the depth sequence (the main transformer has one).
pub struct Block {
    pub qkv: QTensor,
    pub out: QTensor,
    pub gate_in: QTensor,
    pub gate_out: QTensor,
}

pub struct Layer {
    pub norm1: Tensor,
    pub norm2: Tensor,
    pub blocks: Vec<Block>,
}

fn linear(x: &Tensor, w: &QTensor) -> Result<Tensor> {
    Ok(x.apply_op1_no_bwd(w)?)
}

impl Layer {
    /// One frame through the layer. Writes `slot`, then attends to the first `filled` slots.
    pub fn forward(
        &self,
        x: &Tensor,
        block: usize,
        cache: &Cache,
        slot: usize,
        filled: usize,
        rope: Option<&(Tensor, Tensor)>,
    ) -> Result<Tensor> {
        let b = &self.blocks[block];
        let (_, heads, _, head) = cache.k.dims4()?;
        let qkv = linear(&rms_norm(x, &self.norm1, NORM_EPS)?, &b.qkv)?.reshape((3, heads, 1, head))?;
        let (mut q, mut k, v) = (qkv.narrow(0, 0, 1)?, qkv.narrow(0, 1, 1)?, qkv.narrow(0, 2, 1)?);
        if let Some((cos, sin)) = rope {
            q = rope_i(&q.contiguous()?, cos, sin)?;
            k = rope_i(&k.contiguous()?, cos, sin)?;
        }
        cache
            .k
            .slice_set(&k.to_dtype(DType::F16)?.contiguous()?, 2, slot)?;
        cache
            .v
            .slice_set(&v.to_dtype(DType::F16)?.contiguous()?, 2, slot)?;
        // Scale before the product so half precision cannot overflow.
        let q = (q * (head as f64).powf(-0.5))?.to_dtype(DType::F16)?;
        let keys = cache.k.narrow(2, 0, filled)?;
        let scores = q.matmul(&keys.transpose(2, 3)?)?.to_dtype(DType::F32)?;
        let weights = softmax_last_dim(&scores)?.to_dtype(DType::F16)?;
        let y = weights.matmul(&cache.v.narrow(2, 0, filled)?)?;
        let y = y.to_dtype(DType::F32)?.reshape((1, 1, heads * head))?;
        let x = (x + linear(&y, &b.out)?)?;

        let g = linear(&rms_norm(&x, &self.norm2, NORM_EPS)?, &b.gate_in)?;
        Ok((x + linear(&swiglu(&g)?, &b.gate_out)?)?)
    }
}

/// Generates the audio codebooks of one frame, one after another.
struct Depth {
    layers: Vec<Layer>,
    caches: Vec<Cache>,
    inputs: Vec<QTensor>,
    outputs: Vec<QTensor>,
    /// The token fed at each position: text first, then the codebook before it.
    embeddings: Vec<Embedding>,
}

impl Depth {
    fn load(w: &mut Weights) -> Result<Self> {
        let mut layers = vec![];
        for l in 0..DEPTH_LAYERS {
            let p = format!("depformer.layers.{l}");
            let blocks = (0..CODEBOOKS)
                .map(|c| {
                    Ok(Block {
                        qkv: w.q(&format!("{p}.self_attn.in_projs.{c}"))?,
                        out: w.q(&format!("{p}.self_attn.out_projs.{c}"))?,
                        gate_in: w.q(&format!("{p}.gating.{c}.linear_in"))?,
                        gate_out: w.q(&format!("{p}.gating.{c}.linear_out"))?,
                    })
                })
                .collect::<Result<_>>()?;
            layers.push(Layer {
                norm1: w.norm(&format!("{p}.norm1"))?,
                norm2: w.norm(&format!("{p}.norm2"))?,
                blocks,
            });
        }
        let mut embeddings = vec![w.embedding("depformer_text_emb")?];
        for c in 1..CODEBOOKS {
            embeddings.push(w.embedding(&format!("depformer_emb.{}", c - 1))?);
        }
        let head = DEPTH_WIDTH / DEPTH_HEADS;
        Ok(Self {
            layers,
            caches: (0..DEPTH_LAYERS)
                .map(|_| Cache::new(DEPTH_HEADS, CODEBOOKS, head, &w.device))
                .collect::<Result<_>>()?,
            inputs: (0..CODEBOOKS)
                .map(|c| w.q(&format!("depformer_in.{c}")))
                .collect::<Result<_>>()?,
            outputs: (0..CODEBOOKS)
                .map(|c| w.q(&format!("linears.{c}")))
                .collect::<Result<_>>()?,
            embeddings,
        })
    }

    fn sample(&self, hidden: &Tensor, text: u32, how: (f32, usize), rng: &mut StdRng) -> Result<Vec<u32>> {
        let mut tokens = vec![];
        let mut last = text;
        for c in 0..self.inputs.len() {
            let mut row = vec![0f32; DEPTH_WIDTH];
            self.embeddings[c].add_row(last as i32, &mut row);
            let row = Tensor::from_vec(row, (1, 1, DEPTH_WIDTH), hidden.device())?;
            let mut x = (linear(hidden, &self.inputs[c])? + row)?;
            for (layer, cache) in self.layers.iter().zip(&self.caches) {
                x = layer.forward(&x, c, cache, c, c + 1, None)?;
            }
            last = sample(&linear(&x, &self.outputs[c])?, how, rng)?;
            tokens.push(last);
        }
        Ok(tokens)
    }
}

/// Top-k sampling on the CPU. Fails on NaN instead of speaking noise.
fn sample(logits: &Tensor, (temperature, top_k): (f32, usize), rng: &mut StdRng) -> Result<u32> {
    let logits = logits.flatten_all()?.to_vec1::<f32>()?;
    pick(&logits, temperature, top_k, rng.random::<f32>())
}

pub fn pick(logits: &[f32], temperature: f32, top_k: usize, random: f32) -> Result<u32> {
    if logits.iter().any(|l| !l.is_finite()) {
        bail!("the model produced invalid numbers");
    }
    let mut order: Vec<u32> = (0..logits.len() as u32).collect();
    let by_logit = |a: &u32, b: &u32| logits[*b as usize].total_cmp(&logits[*a as usize]);
    if top_k < order.len() {
        order.select_nth_unstable_by(top_k, by_logit);
        order.truncate(top_k);
    }
    let max = order.iter().map(|&i| logits[i as usize]).fold(f32::MIN, f32::max);
    let weight = |i: u32| ((logits[i as usize] - max) / temperature).exp();
    let mut left = random * order.iter().map(|&i| weight(i)).sum::<f32>();
    for &i in &order {
        left -= weight(i);
        if left <= 0.0 {
            return Ok(i);
        }
    }
    Ok(*order.last().context("empty logits")?)
}

/// PROTOTYPE (#181): how forced words are spread over frames.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Pace {
    /// One token per frame.
    Tight,
    /// A word starts every `SPACED_FRAMES`, padding between.
    Spaced,
    /// The model picks when a word starts, we pick which. Starts one after `TIMED_MAX_WAIT` anyway.
    Timed,
}
const SPACED_FRAMES: usize = 4;
const TIMED_MAX_WAIT: usize = 8;
const TIMED_MIN_WAIT: usize = 3;

pub struct PersonaPlex {
    /// PROTOTYPE: words left to say, each a list of tokens.
    forced: std::collections::VecDeque<Vec<u32>>,
    /// Rest of the word being said.
    word: std::collections::VecDeque<u32>,
    pub pace: Pace,
    /// Audio temperature while forcing.
    cool: f32,
    since_word: usize,
    /// What the model picked and what was used in the last frame.
    pub trace: (u32, u32),

    device: Device,
    models: PathBuf,
    layers: Vec<Layer>,
    caches: Vec<Cache>,
    out_norm: Tensor,
    text_out: QTensor,
    /// Text, then 16 audio codebooks. Same order as the token schedule.
    embeddings: Vec<Embedding>,
    depth: Depth,
    codec: Encodec,
    /// Never used for audio. Each call starts from a copy, because Candle's `reset_state` keeps the
    /// position counter and the downsampling buffer. Copies share the weights.
    unused_codec: Encodec,
    tokenizer: Tokenizer,
    rng: StdRng,
    /// Slots in `caches`: this call's voice and prompt, plus `CONTEXT`.
    capacity: usize,
    pinned: usize,
    /// Keys of the voice and prompt as first computed, so moving them never adds up rounding errors.
    prompt_keys: Vec<Tensor>,
    prompt_shift: usize,
    offset: usize,
    /// Tokens waiting for their frame: `schedule[frame % 4][stream]`.
    schedule: [[i32; CACHE_STREAMS]; CACHE_STEPS],
}

impl PersonaPlex {
    pub fn load(dir: &Path, seed: u64, device: &Device) -> Result<Self> {
        let models = dir.join(MODEL);
        let mut w = Weights::open(&models.join("model-q4_k.gguf"), device)?;
        let mut layers = vec![];
        for l in 0..LAYERS {
            let p = format!("transformer.layers.{l}");
            layers.push(Layer {
                norm1: w.norm(&format!("{p}.norm1"))?,
                norm2: w.norm(&format!("{p}.norm2"))?,
                blocks: vec![Block {
                    qkv: w.q(&format!("{p}.self_attn.in_projs.0"))?,
                    out: w.q(&format!("{p}.self_attn.out_projs.0"))?,
                    gate_in: w.q(&format!("{p}.gating.linear_in"))?,
                    gate_out: w.q(&format!("{p}.gating.linear_out"))?,
                }],
            });
        }
        let mut embeddings = vec![w.embedding("text_emb")?];
        for c in 0..16 {
            embeddings.push(w.embedding(&format!("emb.{c}"))?);
        }
        let codec = crate::codec::load(&dir.join("mimi/model.safetensors"), CODEBOOKS, device)?;
        Ok(Self {
            forced: Default::default(),
            word: Default::default(),
            pace: Pace::Timed,
            cool: AUDIO_SAMPLING.0,
            since_word: 0,
            trace: (0, 0),
            layers,
            caches: vec![],
            out_norm: w.norm("out_norm")?,
            text_out: w.q("text_linear")?,
            embeddings,
            depth: Depth::load(&mut w)?,
            codec: codec.clone(),
            unused_codec: codec,
            tokenizer: Tokenizer::load(&dir.join("moshi-common/tokenizer_spm_32k_3.model"))?,
            rng: StdRng::seed_from_u64(seed),
            capacity: 0,
            pinned: 0,
            prompt_keys: vec![],
            prompt_shift: 0,
            offset: 0,
            schedule: [[-1; CACHE_STREAMS]; CACHE_STEPS],
            device: device.clone(),
            models,
        })
    }

    pub fn is_forcing(&self) -> bool {
        !self.forced.is_empty() || !self.word.is_empty()
    }

    /// PROTOTYPE: the text token to use in place of the model's pick.
    fn override_token(&mut self, picked: u32) -> u32 {
        self.since_word += 1;
        if let Some(t) = self.word.pop_front() {
            return t;
        }
        if self.forced.is_empty() {
            return picked;
        }
        let start = match self.pace {
            Pace::Tight => true,
            Pace::Spaced => self.since_word >= SPACED_FRAMES,
            // Only a new word counts: the rest of a word would rush the next one.
            Pace::Timed => {
                self.since_word >= TIMED_MAX_WAIT
                    || (self.since_word >= TIMED_MIN_WAIT && self.tokenizer.piece(picked).starts_with(' '))
            }
        };
        if !start {
            return match self.pace {
                Pace::Spaced if self.since_word + 1 >= SPACED_FRAMES => 0, // "a word comes next"
                Pace::Spaced => TEXT_PAD,
                _ if is_word(picked as i32) => TEXT_PAD, // her own words must not leak in
                _ => picked,
            };
        }
        self.word = self.forced.pop_front().unwrap_or_default().into();
        self.since_word = 0;
        self.word.pop_front().unwrap_or(picked)
    }

    /// One frame through the main transformer. Returns its hidden state.
    fn forward(&mut self, input: Vec<f32>) -> Result<Tensor> {
        let mut x = Tensor::from_vec(input, (1, 1, WIDTH), &self.device)?;
        let rope = rope_at(self.offset, 1, WIDTH / HEADS, &self.device)?;
        self.move_prompt(prompt_shift(self.offset, self.capacity))?;
        let slot = ring_slot(self.offset, self.capacity, self.pinned);
        let filled = (self.offset + 1).min(self.capacity);
        for (layer, cache) in self.layers.iter().zip(&self.caches) {
            x = layer.forward(&x, 0, cache, slot, filled, Some(&rope))?;
        }
        self.offset += 1;
        Ok(rms_norm(&x, &self.out_norm, NORM_EPS)?)
    }

    /// Puts the voice and prompt `shift` frames after where they were first heard.
    fn move_prompt(&mut self, shift: usize) -> Result<()> {
        if shift == self.prompt_shift {
            return Ok(());
        }
        let (cos, sin) = rope_at(shift, self.pinned, WIDTH / HEADS, &self.device)?;
        for (cache, keys) in self.caches.iter().zip(&self.prompt_keys) {
            let keys = rope_i(&keys.to_dtype(DType::F32)?, &cos, &sin)?;
            cache.k.slice_set(&keys.to_dtype(DType::F16)?, 2, 0)?;
        }
        self.prompt_shift = shift;
        Ok(())
    }

    fn scheduled_input(&self) -> Vec<f32> {
        let mut sum = vec![0f32; WIDTH];
        for (stream, table) in self.embeddings.iter().enumerate() {
            let token = if self.offset <= DELAYS[stream] {
                if stream == 0 {
                    TEXT_START
                } else {
                    AUDIO_START
                }
            } else {
                self.schedule[self.offset % CACHE_STEPS][stream]
            };
            table.add_row(token, &mut sum);
        }
        sum
    }

    fn schedule(&mut self, first_stream: usize, tokens: &[i32]) {
        for (i, &t) in tokens.iter().enumerate() {
            let s = first_stream + i;
            self.schedule[(self.offset + DELAYS[s]) % CACHE_STEPS][s] = t;
        }
    }

    /// A prompt frame: every token is known, so nothing is sampled.
    pub fn reseed(&mut self, seed: u64) {
        self.rng = StdRng::seed_from_u64(seed);
    }

    fn prompt_frame(&mut self, text: u32) -> Result<()> {
        let mut frame = SILENT_FRAME;
        frame[0] = text as i32;
        self.schedule(0, &frame);
        let input = self.scheduled_input();
        self.forward(input)?;
        Ok(())
    }
}

impl Engine for PersonaPlex {
    fn force(&mut self, command: &str) {
        match command {
            "/tight" => self.pace = Pace::Tight,
            "/spaced" => self.pace = Pace::Spaced,
            "/timed" => self.pace = Pace::Timed,
            "/stop" => {
                self.forced.clear();
                self.word.clear();
            }
            c if c.starts_with("/cool ") => self.cool = c[6..].trim().parse().unwrap_or(AUDIO_SAMPLING.0),
            // The result as a system note in the middle of the call. Blocks: one frame per token.
            c if c.starts_with("/prime ") => {
                let t0 = std::time::Instant::now();
                let note = self.tokenizer.encode(&format!("<system> {} <system>", c[7..].trim()));
                let n = note.len();
                for t in note {
                    self.prompt_frame(t).expect("prime");
                }
                self.device.synchronize().expect("prime");
                eprintln!("primed {n} tokens in {} ms", t0.elapsed().as_millis());
            }
            text => {
                for t in self.tokenizer.encode(text.trim()) {
                    let new = self.tokenizer.piece(t).starts_with(' ');
                    match self.forced.back_mut() {
                        Some(w) if !new => w.push(t),
                        _ => self.forced.push_back(vec![t]),
                    }
                }
                self.since_word = TIMED_MAX_WAIT; // start now
            }
        }
    }

    fn begin(&mut self, voice: &str, prompt: &str) -> Result<()> {
        self.forced.clear();
        self.word.clear();
        let file = self.models.join(format!("voices/{voice}.gguf"));
        ensure!(file.is_file(), "unknown voice: {voice}");
        let voice = load_voice(&file, WIDTH)?;
        let text = match prompt.trim() {
            "" => vec![],
            p => self.tokenizer.encode(&format!("<system> {p} <system>")),
        };
        let frames = voice.embeddings.len() + text.len() + 2 * PROMPT_SILENCE_FRAMES;
        ensure!(
            frames < CONTEXT,
            "the prompt is too long: {frames} of {CONTEXT} frames"
        );

        if self.capacity != frames + CONTEXT {
            self.capacity = 0;
            self.caches.clear(); // free the old ones first: GPU memory is tight
            self.caches = (0..LAYERS)
                .map(|_| Cache::new(HEADS, frames + CONTEXT, WIDTH / HEADS, &self.device))
                .collect::<Result<_>>()?;
            self.capacity = frames + CONTEXT;
        }
        self.codec = self.unused_codec.clone();
        (self.offset, self.pinned, self.prompt_shift) = (0, 0, 0);
        for e in voice.embeddings {
            self.forward(e)?;
        }
        self.schedule = voice.cache;
        for _ in 0..PROMPT_SILENCE_FRAMES {
            self.prompt_frame(TEXT_PAD)?;
        }
        for t in text {
            self.prompt_frame(t)?;
        }
        for _ in 0..PROMPT_SILENCE_FRAMES {
            self.prompt_frame(TEXT_PAD)?;
        }
        self.pinned = self.offset; // a full ring overwrites the call, never the voice or prompt
        self.prompt_keys = self
            .caches
            .iter()
            .map(|c| c.k.narrow(2, 0, self.pinned)?.contiguous())
            .collect::<candle_core::Result<_>>()?;
        self.device.synchronize()?;
        Ok(())
    }

    fn step(&mut self, input: &[f32]) -> Result<Option<(Vec<f32>, String)>> {
        let pcm = Tensor::from_slice(input, (1, 1, FRAME_SAMPLES), &self.device)?;
        let codes = self.codec.encode_step(&StreamTensor::from_tensor(pcm))?;
        let Some(codes) = codes.as_option() else {
            return Ok(None);
        };
        let learner: Vec<i32> = codes
            .to_dtype(DType::U32)?
            .flatten_all()?
            .to_vec1::<u32>()?
            .iter()
            .map(|&t| t as i32)
            .collect();
        ensure!(
            learner.len() == CODEBOOKS,
            "the codec returned {} tokens",
            learner.len()
        );
        self.schedule(1 + CODEBOOKS, &learner);

        let input = self.scheduled_input();
        let hidden = self.forward(input)?;
        let text = sample(&linear(&hidden, &self.text_out)?, TEXT_SAMPLING, &mut self.rng)?;
        let picked = text;
        let how = if self.is_forcing() { (self.cool, AUDIO_SAMPLING.1) } else { AUDIO_SAMPLING };
        let text = self.override_token(picked);
        self.trace = (picked, text);
        let audio = self.depth.sample(&hidden, text, how, &mut self.rng)?;

        let now = self.offset % CACHE_STEPS;
        self.schedule[now][0] = text as i32;
        for c in 0..CODEBOOKS {
            self.schedule[now][1 + c] = audio[c] as i32;
        }
        // Codebooks 2 to 8 belong to the frame before the one they were generated in.
        let ready = |s: usize| self.schedule[(self.offset - 1 + DELAYS[s]) % CACHE_STEPS][s];
        let text = ready(0);
        let codes: Vec<u32> = (1..=CODEBOOKS).map(|s| ready(s) as u32).collect();
        let codes = Tensor::from_vec(codes, (1, CODEBOOKS, 1), &self.device)?;
        let pcm = self.codec.decode_step(&StreamTensor::from_tensor(codes))?;
        let Some(pcm) = pcm.as_option() else {
            return Ok(None);
        };
        let text = if is_word(text) {
            self.tokenizer.piece(text as u32)
        } else {
            String::new()
        };
        Ok(Some((pcm.flatten_all()?.to_vec1::<f32>()?, text)))
    }
}
