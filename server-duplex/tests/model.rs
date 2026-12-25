use candle_core::quantized::{GgmlDType, QTensor};
use candle_core::{Device, Tensor};
use candle_nn::rotary_emb::rope_i;
use server_duplex::model::*;

#[test]
fn full_ring_keeps_the_prompt() {
    let slots: Vec<usize> = (0..12).map(|o| ring_slot(o, 6, 2)).collect();
    assert_eq!(slots, [0, 1, 2, 3, 4, 5, 2, 3, 4, 5, 2, 3]);
}

#[test]
fn a_full_ring_holds_the_prompt_and_the_last_60_seconds() {
    for prompt in [125, 90] {
        let mut ring = vec![0; prompt + 750];
        for offset in 0..5000 {
            ring[ring_slot(offset, prompt + 750, prompt)] = offset;
        }
        ring.sort_unstable();
        assert!(ring.into_iter().eq((0..prompt).chain(4250..5000)));
    }
}

#[test]
fn padding_and_special_tokens_are_not_words() {
    let words: Vec<i32> = [-1, 3, 0, 1, 2, 10, 3, 11]
        .into_iter()
        .filter(|&t| is_word(t))
        .collect();
    assert_eq!(words, [10, 11]);
}

#[test]
fn the_prompt_stays_just_behind_the_call() {
    for offset in 0..70_000 {
        let shift = prompt_shift(offset, 751);
        let oldest = offset.saturating_sub(751); // of the ring, measured from the prompt's end
        assert!(shift <= oldest && oldest - shift < PROMPT_MOVE_FRAMES);
    }
}

#[test]
fn moving_keys_equals_hearing_them_later() {
    let keys = Tensor::randn(0f32, 1f32, (1, 2, 3, 128), &Device::Cpu).unwrap();
    let at = |x: &Tensor, position| {
        let (cos, sin) = rope_at(position, 3, 128, &Device::Cpu).unwrap();
        rope_i(x, &cos, &sin).unwrap()
    };
    let moved = at(&at(&keys, 120), 4000);
    let diff = (moved - at(&keys, 4120))
        .unwrap()
        .abs()
        .unwrap()
        .max_all()
        .unwrap();
    assert!(diff.to_scalar::<f32>().unwrap() < 5e-3);
}

#[test]
fn embedding_rows_match_candle() {
    let t = Tensor::randn(0f32, 1f32, (3, 64), &Device::Cpu).unwrap();
    let q = QTensor::quantize(&t, GgmlDType::Q4_0).unwrap();
    let want = q.dequantize(&Device::Cpu).unwrap().to_vec2::<f32>().unwrap();
    let e = Embedding {
        rows: q.data().unwrap().into_owned(),
        width: 64,
    };
    let mut got = vec![0f32; 64];
    e.add_row(-1, &mut got);
    assert_eq!(got, vec![0f32; 64]);
    e.add_row(2, &mut got);
    assert_eq!(got, want[2]);
}

#[test]
fn sampling_stays_in_top_k_and_rejects_nan() {
    let logits = [0.0, 5.0, 4.0, -1.0];
    for r in [0.0, 0.3, 0.6, 0.999] {
        assert!([1, 2].contains(&pick(&logits, 1.0, 2, r).unwrap()));
    }
    assert!(pick(&[0.0, f32::NAN], 1.0, 2, 0.5).is_err());
}

/// Same layer, same full ring, on both devices. The CPU also rounds its inputs to 8 bits, hence the 3%.
#[cfg(feature = "metal")]
#[test]
fn metal_matches_the_cpu() {
    use candle_core::DType;
    const W: usize = 1024;
    let random = |shape: (usize, usize)| Tensor::randn(0f32, 0.03f32, shape, &Device::Cpu).unwrap();
    let weights = [(3 * W, W), (W, W), (2 * W, W), (W, W)].map(random);
    let frames: Vec<Tensor> = (0..12).map(|_| random((1, W)).unsqueeze(0).unwrap()).collect();
    let run = |d: &Device| -> Vec<f32> {
        let [qkv, out, gate_in, gate_out] = weights
            .each_ref()
            .map(|w| QTensor::quantize_onto(w, GgmlDType::Q4_0, d).unwrap());
        let norm = Tensor::ones(W, DType::F32, d).unwrap();
        let layer = Layer {
            norm1: norm.clone(),
            norm2: norm,
            blocks: vec![Block {
                qkv,
                out,
                gate_in,
                gate_out,
            }],
        };
        let cache = Cache::new(16, 8, 64, d).unwrap();
        let step = |(f, x): (usize, &Tensor)| {
            let rope = rope_at(f, 1, 64, d).unwrap();
            let x = x.to_device(d).unwrap();
            let y = layer.forward(
                &x,
                0,
                &cache,
                ring_slot(f, 8, 3),
                (0, (f + 1).min(8)),
                Some(&rope),
            );
            y.unwrap().flatten_all().unwrap().to_vec1::<f32>().unwrap()
        };
        frames.iter().enumerate().flat_map(step).collect()
    };
    let (cpu, gpu) = (run(&Device::Cpu), run(&Device::new_metal(0).unwrap()));
    let sum = |v: &mut dyn Iterator<Item = f32>| v.map(|x| x * x).sum::<f32>();
    let off = sum(&mut cpu.iter().zip(&gpu).map(|(a, b)| a - b)) / sum(&mut cpu.iter().copied());
    assert!(off.sqrt() < 0.03, "{}", off.sqrt());
}
