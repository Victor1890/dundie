//! One conversation at a time over localhost TCP. The clients are `backend/app/call/relay.py` and `scripts/talk.rs`.
//! Frame: 1 byte type, 4 bytes big-endian length, payload. Audio is float32 little-endian, 24 kHz.
use anyhow::{bail, Result};
use std::io::{Read, Write};
use std::net::{TcpListener, TcpStream};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{mpsc, Arc};
use std::time::Duration;

pub const FRAME_SAMPLES: usize = 1920;
pub const FRAME_BYTES: usize = FRAME_SAMPLES * 4;
const MAX_PAYLOAD: usize = 64 * 1024;
pub const START: u8 = 1;
pub const AUDIO: u8 = 2;
pub const END: u8 = 3;
pub const READY: u8 = 4;
pub const TEXT: u8 = 5;
pub const BUSY: u8 = 6;
pub const ERROR: u8 = 7;
/// PROTOTYPE (#181): words for Eimy to say, or /tight /spaced /timed /stop.
pub const FORCE: u8 = 8;

pub trait Engine {
    /// Prepares a conversation. May take seconds.
    fn begin(&mut self, voice: &str, prompt: &str) -> Result<()>;
    fn force(&mut self, _command: &str) {}
    /// One 80 ms frame in. One frame and its text out, or None when no frame is ready.
    fn step(&mut self, input: &[f32]) -> Result<Option<(Vec<f32>, String)>>;
}

pub fn read_frame(s: &mut TcpStream) -> Result<(u8, Vec<u8>)> {
    let mut head = [0; 5];
    s.read_exact(&mut head)?;
    let len = u32::from_be_bytes([head[1], head[2], head[3], head[4]]) as usize;
    if len > MAX_PAYLOAD {
        bail!("frame of {len} bytes");
    }
    let mut payload = vec![0; len];
    s.read_exact(&mut payload)?;
    Ok((head[0], payload))
}

pub fn write_frame(s: &mut TcpStream, kind: u8, payload: &[u8]) -> std::io::Result<()> {
    let mut frame = Vec::with_capacity(5 + payload.len());
    frame.push(kind);
    frame.extend((payload.len() as u32).to_be_bytes());
    frame.extend(payload);
    s.write_all(&frame)
}

fn parse_start(payload: &[u8]) -> Result<(String, String)> {
    let start: serde_json::Value = serde_json::from_slice(payload).unwrap_or_default();
    let voice = start["voice"].as_str().unwrap_or_default();
    if voice.is_empty() || voice.len() > 32 || !voice.bytes().all(|b| b.is_ascii_alphanumeric()) {
        bail!("start: bad or missing voice");
    }
    let Some(prompt) = start["prompt"].as_str() else {
        bail!("start: missing prompt");
    };
    Ok((voice.into(), prompt.into()))
}

/// Ok when the client left. Err carries a message for the client.
fn converse(engine: &mut dyn Engine, s: &mut TcpStream) -> Result<()> {
    s.set_nodelay(true)?;
    s.set_read_timeout(Some(Duration::from_secs(10)))?; // a dead peer must not hold the model forever
    let Ok((START, payload)) = read_frame(s) else {
        return Ok(());
    };
    let (voice, prompt) = parse_start(&payload)?;
    engine.begin(&voice, &prompt)?;
    talk(engine, s)
}

fn talk(engine: &mut dyn Engine, s: &mut TcpStream) -> Result<()> {
    if write_frame(s, READY, &[]).is_err() {
        return Ok(());
    }
    while let Ok((kind, payload)) = read_frame(s) {
        if kind == END {
            break;
        }
        if kind == FORCE {
            engine.force(&String::from_utf8_lossy(&payload));
            continue;
        }
        if kind != AUDIO || payload.len() != FRAME_BYTES {
            continue;
        }
        let input: Vec<f32> = payload
            .as_chunks()
            .0
            .iter()
            .map(|b| f32::from_le_bytes(*b))
            .collect();
        let Some((pcm, text)) = engine.step(&input)? else {
            continue;
        };
        let pcm: Vec<u8> = pcm.iter().flat_map(|v| v.to_le_bytes()).collect();
        if write_frame(s, AUDIO, &pcm).is_err()
            || (!text.is_empty() && write_frame(s, TEXT, text.as_bytes()).is_err())
        {
            break;
        }
    }
    Ok(())
}

/// Accepts clients until the process stops. A second client during a conversation gets BUSY.
/// Every conversation runs on the calling thread: CUDA state belongs to the thread that made it.
pub fn serve(mut engine: impl Engine, listener: TcpListener) -> Result<()> {
    let busy = Arc::new(AtomicBool::new(false));
    let (calls, waiting) = mpsc::channel();
    let accept_busy = busy.clone();
    std::thread::spawn(move || {
        for s in listener.incoming() {
            let Ok(mut s) = s else { continue };
            if accept_busy.swap(true, Ordering::SeqCst) {
                let _ = write_frame(&mut s, BUSY, &[]);
            } else if calls.send(s).is_err() {
                return;
            }
        }
    });
    for mut s in waiting {
        if let Err(e) = converse(&mut engine, &mut s) {
            eprintln!("call failed: {e:#}");
            let _ = write_frame(&mut s, ERROR, e.to_string().as_bytes());
        }
        drop(s);
        busy.store(false, Ordering::SeqCst);
    }
    Ok(())
}
