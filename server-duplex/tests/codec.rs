use candle_core::{DType, Device, Tensor};
use candle_transformers::models::mimi::encodec::Encodec;
use server_duplex::codec::*;
use std::path::Path;

/// A second call must encode exactly like the first, whatever the first one heard.
#[test]
fn a_copy_of_the_unused_codec_forgets_the_last_call() {
    use candle_core::StreamTensor;
    let Ok(path) = std::env::var("DUPLEX_CODEC") else {
        eprintln!("skipped: set DUPLEX_CODEC to Mimi's model.safetensors");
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
