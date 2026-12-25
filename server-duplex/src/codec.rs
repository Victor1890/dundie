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

fn rename(name: &str) -> String {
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

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn names_follow_the_transformers_layout() {
        for (from, to) in [
            ("encoder.model.0.conv.conv.weight", "encoder.layers.0.conv.weight"),
            (
                "decoder.model.11.convtr.convtr.bias",
                "decoder.layers.11.conv.bias",
            ),
            ("downsample.conv.conv.conv.weight", "downsample.conv.weight"),
            ("upsample.convtr.convtr.convtr.weight", "upsample.conv.weight"),
            (
                "quantizer.rvq_first.vq.layers.0._codebook.embedding_sum",
                "quantizer.semantic_residual_vector_quantizer.layers.0.codebook.embed_sum",
            ),
            (
                "decoder_transformer.transformer.layers.3.layer_scale_2.scale",
                "decoder_transformer.layers.3.mlp_layer_scale.scale",
            ),
        ] {
            assert_eq!(rename(from), to);
        }
    }

    /// A second call must encode exactly like the first, whatever the first one heard.
    #[test]
    fn a_copy_of_the_unused_codec_forgets_the_last_call() {
        use candle_core::StreamTensor;
        let Ok(path) = std::env::var("DUPLEX_CODEC") else {
            eprintln!("skipped: set DUPLEX_CODEC to tokenizer-e351c8d8-checkpoint125.safetensors");
            return;
        };
        let unused = load(Path::new(&path), 8, &Device::Cpu).unwrap();
        let call = |codec: &mut Encodec| -> Vec<Vec<u32>> {
            (0..4)
                .map(|f| {
                    let wave = (0..1920)
                        .map(|i| ((f * 1920 + i) as f32 * 0.05).sin() * 0.3)
                        .collect();
                    let pcm = Tensor::from_vec(wave, (1, 1, 1920), &Device::Cpu).unwrap();
                    let codes = codec.encode_step(&StreamTensor::from_tensor(pcm)).unwrap();
                    let codes = codes.as_option().unwrap().to_dtype(DType::U32).unwrap();
                    codes.flatten_all().unwrap().to_vec1().unwrap()
                })
                .collect()
        };
        let mut codec = unused.clone();
        let first = call(&mut codec);
        codec.reset_state();
        eprintln!("reset_state alone is enough: {}", call(&mut codec) == first);
        assert_eq!(call(&mut unused.clone()), first);
    }
}
