//! Loads Kyutai's original Mimi checkpoint into Candle's Mimi, which expects the transformers layout.
//! Same renames and rotary permutation as transformers' `convert_mimi_checkpoint_to_pytorch.py`.
use anyhow::{Context, Result};
use candle_core::{safetensors, DType, Device, Tensor};
use candle_nn::VarBuilder;
use candle_transformers::models::mimi::encodec::{Config, Encodec};
use std::{collections::HashMap, path::Path};

const HEADS: usize = 8;
/// Codec positions, 25 per second. Candle's default of 8192 ends a call after 5.5 minutes.
const MAX_POSITIONS: usize = 65536; // 43 minutes
const _: () = assert!(MAX_POSITIONS > 25 * 60 * 15, "a 15-minute call must fit");

/// Order matters: longer names first.
const RENAMES: [(&str, &str); 20] = [
    ("conv.conv.conv", "conv"),
    ("convtr.convtr.convtr", "conv"),
    ("conv.conv", "conv"),
    ("convtr.convtr", "conv"),
    ("rvq_first.vq", "semantic_residual_vector_quantizer"),
    ("rvq_first", "semantic_residual_vector_quantizer"),
    ("rvq_rest.vq", "acoustic_residual_vector_quantizer"),
    ("rvq_rest", "acoustic_residual_vector_quantizer"),
    ("_codebook", "codebook"),
    ("_initialized", "initialized"),
    ("embedding_sum", "embed_sum"),
    ("coder.model", "coder.layers"),
    ("transformer.transformer", "transformer"),
    ("linear1", "mlp.fc1"),
    ("linear2", "mlp.fc2"),
    ("self_attn.out_proj", "self_attn.o_proj"),
    ("norm1", "input_layernorm"),
    ("norm2", "post_attention_layernorm"),
    ("layer_scale_1", "self_attn_layer_scale"),
    ("layer_scale_2", "mlp_layer_scale"),
];

pub fn rename(name: &str) -> String {
    RENAMES
        .iter()
        .fold(name.to_string(), |n, (from, to)| n.replace(from, to))
}

/// Kyutai rotates neighbouring pairs, transformers rotates the two halves of each head.
fn permute(w: &Tensor) -> Result<Tensor> {
    let (rows, cols) = w.dims2()?;
    Ok(w.reshape((HEADS, rows / HEADS / 2, 2, cols))?
        .transpose(1, 2)?
        .reshape((rows, cols))?)
}

pub fn load(path: &Path, codebooks: usize, device: &Device) -> Result<Encodec> {
    let mut tensors = HashMap::new();
    for (name, t) in safetensors::load(path, &Device::Cpu).with_context(|| path.display().to_string())? {
        let name = rename(&name);
        let Some(prefix) = name.strip_suffix("in_proj_weight") else {
            tensors.insert(name, t);
            continue;
        };
        let rows = t.dim(0)? / 3;
        let part = |i: usize| t.narrow(0, i * rows, rows);
        tensors.insert(format!("{prefix}q_proj.weight"), permute(&part(0)?)?);
        tensors.insert(format!("{prefix}k_proj.weight"), permute(&part(1)?)?);
        tensors.insert(format!("{prefix}v_proj.weight"), part(2)?.contiguous()?);
    }
    let mut config = Config::v0_1(Some(codebooks));
    config.transformer.max_seq_len = MAX_POSITIONS;
    Ok(Encodec::new(
        config,
        VarBuilder::from_tensors(tensors, DType::F32, device),
    )?)
}
