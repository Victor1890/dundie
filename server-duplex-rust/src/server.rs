//! One conversation at a time over localhost TCP. Same protocol and rules as `duplex/mlx/server.py`.
//! Frame: 1 byte type, 4 bytes big-endian length, payload. Audio is float32 little-endian, 24 kHz.
use anyhow::{bail, Result};
use std::io::{Read, Write};
use std::net::{TcpListener, TcpStream};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{mpsc, Arc};
use std::time::Duration;

pub const FRAME_SAMPLES: usize = 1920;
const FRAME_BYTES: usize = FRAME_SAMPLES * 4;
const MAX_PAYLOAD: usize = 64 * 1024;
pub const START: u8 = 1;
pub const AUDIO: u8 = 2;
pub const END: u8 = 3;
pub const READY: u8 = 4;
pub const TEXT: u8 = 5;
pub const BUSY: u8 = 6;
pub const ERROR: u8 = 7;

pub trait Engine {
    /// Prepares a conversation. May take seconds.
    fn begin(&mut self, voice: &str, prompt: &str) -> Result<()>;
    /// One 80 ms frame in. One frame and its text out, or None when no frame is ready.
    fn step(&mut self, input: &[f32]) -> Result<Option<(Vec<f32>, String)>>;
    fn end(&mut self);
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
    let result = talk(engine, s);
    engine.end();
    result
}

fn talk(engine: &mut dyn Engine, s: &mut TcpStream) -> Result<()> {
    if write_frame(s, READY, &[]).is_err() {
        return Ok(());
    }
    while let Ok((kind, payload)) = read_frame(s) {
        if kind == END {
            break;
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

#[cfg(test)]
mod tests {
    use super::*;
    use std::io::ErrorKind;
    use std::net::SocketAddr;
    use std::sync::Mutex;
    use std::thread::ThreadId;

    #[derive(Default)]
    struct Log {
        began: Vec<(String, String)>,
        ended: usize,
        threads: Vec<ThreadId>,
    }
    struct Fake(Arc<Mutex<Log>>);

    impl Engine for Fake {
        fn begin(&mut self, voice: &str, prompt: &str) -> Result<()> {
            if voice == "BAD" {
                bail!("unknown voice: BAD");
            }
            let mut log = self.0.lock().unwrap();
            log.began.push((voice.into(), prompt.into()));
            log.threads.push(std::thread::current().id());
            Ok(())
        }
        fn step(&mut self, input: &[f32]) -> Result<Option<(Vec<f32>, String)>> {
            let word = if input[0] == 0.0 { "" } else { "hi" };
            Ok(Some((input.iter().map(|v| v * 2.0).collect(), word.into())))
        }
        fn end(&mut self) {
            self.0.lock().unwrap().ended += 1;
        }
    }

    fn server() -> (SocketAddr, Arc<Mutex<Log>>) {
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let addr = listener.local_addr().unwrap();
        let log = Arc::new(Mutex::new(Log::default()));
        let engine = Fake(log.clone());
        std::thread::spawn(move || serve(engine, listener));
        (addr, log)
    }

    /// Sends START and returns the reply. Retries while the last call is still closing.
    fn start(addr: SocketAddr, json: &str) -> (TcpStream, u8, Vec<u8>) {
        for _ in 0..100 {
            let mut s = TcpStream::connect(addr).unwrap();
            let _ = write_frame(&mut s, START, json.as_bytes());
            if let Ok((kind, payload)) = read_frame(&mut s) {
                if kind != BUSY {
                    return (s, kind, payload);
                }
            }
            std::thread::sleep(Duration::from_millis(20));
        }
        panic!("server stayed busy");
    }

    const CALL: &str = r#"{"voice": "VARF0", "prompt": "Be Eimy."}"#;

    fn quarter_frame() -> Vec<u8> {
        0.25f32.to_le_bytes().repeat(FRAME_SAMPLES)
    }

    #[test]
    fn a_call_gets_ready_audio_and_text() {
        let (addr, log) = server();
        let (mut s, kind, _) = start(
            addr,
            r#"{"voice": "VARF0", "prompt": "You are \"Eimy\".\nBe kind."}"#,
        );
        assert_eq!(kind, READY);
        assert_eq!(
            log.lock().unwrap().began,
            [("VARF0".into(), "You are \"Eimy\".\nBe kind.".into())]
        );
        for _ in 0..3 {
            write_frame(&mut s, AUDIO, &quarter_frame()).unwrap();
            assert_eq!(
                read_frame(&mut s).unwrap(),
                (AUDIO, 0.5f32.to_le_bytes().repeat(FRAME_SAMPLES))
            );
            assert_eq!(read_frame(&mut s).unwrap(), (TEXT, b"hi".to_vec()));
        }
        write_frame(&mut s, END, &[]).unwrap();
        assert!(read_frame(&mut s).is_err()); // closed
        assert_eq!(log.lock().unwrap().ended, 1);
        assert_eq!(start(addr, CALL).1, READY);
    }

    #[test]
    fn a_frame_without_a_word_sends_no_text() {
        let (addr, _) = server();
        let (mut s, ..) = start(addr, CALL);
        for _ in 0..2 {
            write_frame(&mut s, AUDIO, &[0; FRAME_BYTES]).unwrap();
        }
        write_frame(&mut s, END, &[]).unwrap();
        let kinds: Vec<u8> = std::iter::from_fn(|| read_frame(&mut s).ok().map(|f| f.0)).collect();
        assert_eq!(kinds, [AUDIO, AUDIO]);
    }

    /// The backend's health check connects, waits, and leaves. It reads silence as "up".
    #[test]
    fn an_idle_probe_hears_nothing_and_frees_the_server() {
        let (addr, log) = server();
        let mut probe = TcpStream::connect(addr).unwrap();
        probe.set_read_timeout(Some(Duration::from_millis(200))).unwrap();
        let silence = probe.read(&mut [0; 1]).unwrap_err().kind();
        assert!(matches!(silence, ErrorKind::WouldBlock | ErrorKind::TimedOut));
        drop(probe);
        let (_call, kind, _) = start(addr, CALL);
        assert_eq!(kind, READY);
        let log = log.lock().unwrap();
        assert_eq!((log.began.len(), log.ended), (1, 0)); // the probe never reached the engine
    }

    #[test]
    fn a_wrong_size_audio_frame_is_skipped() {
        let (addr, _) = server();
        let (mut s, ..) = start(addr, CALL);
        write_frame(&mut s, AUDIO, &[0; 10]).unwrap();
        write_frame(&mut s, AUDIO, &quarter_frame()).unwrap();
        assert_eq!(read_frame(&mut s).unwrap().0, AUDIO);
        assert_eq!(read_frame(&mut s).unwrap().0, TEXT);
        write_frame(&mut s, END, &[]).unwrap();
        assert!(read_frame(&mut s).is_err()); // one answer, not two
    }

    #[test]
    fn a_second_client_gets_busy() {
        let (addr, _) = server();
        let (_first, kind, _) = start(addr, CALL);
        assert_eq!(kind, READY);
        let mut second = TcpStream::connect(addr).unwrap();
        assert_eq!(read_frame(&mut second).unwrap().0, BUSY);
    }

    #[test]
    fn a_disconnect_frees_the_server() {
        let (addr, log) = server();
        drop(start(addr, CALL));
        let (_second, kind, _) = start(addr, CALL);
        assert_eq!(kind, READY);
        assert_eq!(log.lock().unwrap().ended, 1);
    }

    /// CUDA fails with "invalid device context" when a later call runs on another thread.
    #[test]
    fn all_calls_run_on_one_thread() {
        let (addr, log) = server();
        for _ in 0..3 {
            assert_eq!(start(addr, CALL).1, READY);
        }
        let threads = &log.lock().unwrap().threads;
        assert!(threads.iter().all(|t| *t == threads[0]));
    }

    #[test]
    fn refusals_leave_the_server_usable() {
        let (addr, log) = server();
        for bad in [
            r#"{"voice": "../etc/passwd", "prompt": ""}"#,
            r#"{"voice": "VARF0"}"#,
            "{}",
            "not json",
        ] {
            assert_eq!(start(addr, bad).1, ERROR, "{bad}");
        }
        let (_, kind, message) = start(addr, r#"{"voice": "BAD", "prompt": ""}"#);
        assert_eq!((kind, message), (ERROR, b"unknown voice: BAD".to_vec()));
        assert_eq!(log.lock().unwrap().ended, 0); // nothing began, so nothing to end
        assert_eq!(start(addr, CALL).1, READY);
    }
}
