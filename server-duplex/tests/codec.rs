use candle_core::{DType, Device, Tensor};
use candle_transformers::models::mimi::encodec::Encodec;
use server_duplex::codec::*;
use std::path::Path;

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
