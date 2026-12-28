//! Loads Mimi with room for long calls: Candle's own loader keeps the default limit.
use anyhow::{Context, Result};
use candle_core::{safetensors, DType, Device};
use candle_nn::VarBuilder;
use candle_transformers::models::mimi::encodec::{Config, Encodec};
use std::path::Path;

/// Codec positions, 25 per second. Candle's default of 8192 ends a call after 5.5 minutes.
const MAX_POSITIONS: usize = 65536; // 43 minutes
const _: () = assert!(MAX_POSITIONS > 25 * 60 * 15, "a 15-minute call must fit");

pub fn load(path: &Path, codebooks: usize, device: &Device) -> Result<Encodec> {
    let tensors = safetensors::load(path, &Device::Cpu).with_context(|| path.display().to_string())?;
    let mut config = Config::v0_1(Some(codebooks));
    config.transformer.max_seq_len = MAX_POSITIONS;
    Ok(Encodec::new(
        config,
        VarBuilder::from_tensors(tensors, DType::F32, device),
    )?)
}
