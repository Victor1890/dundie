use anyhow::{bail, Result};
use server_duplex::server::*;
use std::io::ErrorKind;
use std::io::Read;
use std::net::SocketAddr;
use std::net::{TcpListener, TcpStream};
use std::sync::Arc;
use std::sync::Mutex;
use std::thread::ThreadId;
use std::time::Duration;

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
