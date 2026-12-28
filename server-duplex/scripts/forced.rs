//! PROTOTYPE for ticket #181, throwaway: can Eimy say forced words in her own voice?
//! usage: forced MODELS OUT PLAN...   One PLAN is `name:seed:seconds:event;event`.
//! Event: `2.0=play:file.f32` (learner audio) or `6.5=force:text` or `9=force:/stop`, by time in s.
//! Writes OUT/name.eimy.f32, OUT/name.learner.f32 and OUT/name.tsv (frame, ms, level, picked, used, forcing).
use anyhow::{Context, Result};
use candle_core::Device;
use server_duplex::{model::PersonaPlex, server::Engine, server::FRAME_SAMPLES};
use std::{fmt::Write, fs, path::Path, time::Instant};

const PROMPT: &str = include_str!("../../backend/app/prompts/teachers/eimy-duplex.txt");

fn floats(path: &str) -> Result<Vec<f32>> {
    Ok(fs::read(path)
        .with_context(|| path.to_string())?
        .chunks_exact(4)
        .map(|b| f32::from_le_bytes(b.try_into().unwrap()))
        .collect())
}
fn save(path: &Path, x: &[f32]) -> Result<()> {
    Ok(fs::write(path, x.iter().flat_map(|v| v.to_le_bytes()).collect::<Vec<u8>>())?)
}

fn main() -> Result<()> {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let out = Path::new(&args[1]);
    let mut engine = PersonaPlex::load(Path::new(&args[0]), 1, &Device::new_cuda(0)?)?;
    for plan in &args[2..] {
        let p: Vec<&str> = plan.splitn(4, ':').collect();
        let frames = (p[2].parse::<f32>()? * 12.5) as usize;
        let mut learner = vec![0f32; frames * FRAME_SAMPLES];
        let mut forces = vec![];
        for e in p[3].split(';') {
            let (at, what) = e.split_once('=').context("event")?;
            let at: f32 = at.parse()?;
            match what.split_once(':').context("event")? {
                ("play", f) => {
                    let start = (at * 24000.0) as usize;
                    for (i, v) in floats(f)?.into_iter().enumerate() {
                        if let Some(x) = learner.get_mut(start + i) {
                            *x += v;
                        }
                    }
                }
                (_, text) => forces.push(((at * 12.5) as usize, text)),
            }
        }
        engine.reseed(p[1].parse()?);
        engine.begin("VARF0", PROMPT.trim())?;
        let (mut eimy, mut log, mut words, mut slow, mut was) = (vec![], String::new(), String::new(), 0f32, false);
        for f in 0..frames {
            for (at, text) in &forces {
                if *at == f {
                    engine.force(text);
                }
            }
            let t = Instant::now();
            let step = engine.step(&learner[f * FRAME_SAMPLES..][..FRAME_SAMPLES])?;
            let ms = t.elapsed().as_secs_f32() * 1000.0;
            slow = slow.max(ms);
            let (pcm, text) = step.unwrap_or((vec![0.0; FRAME_SAMPLES], String::new()));
            let level = (pcm.iter().map(|v| v * v).sum::<f32>() / pcm.len() as f32).sqrt();
            let on = engine.is_forcing();
            if on != was {
                words += if on { " [[" } else { "" };
            }
            words += &text;
            if !on && was {
                words += "]]";
            }
            was = on;
            writeln!(log, "{f}\t{ms:.0}\t{level:.4}\t{}\t{}\t{on}\t{text}", engine.trace.0, engine.trace.1)?;
            eimy.extend(pcm);
        }
        println!("{} (slowest frame {slow:.0} ms):{words}\n", p[0]);
        save(&out.join(format!("{}.eimy.f32", p[0])), &eimy)?;
        save(&out.join(format!("{}.learner.f32", p[0])), &learner)?;
        fs::write(out.join(format!("{}.tsv", p[0])), log)?;
    }
    Ok(())
}
