use anyhow::Result;
use server_duplex::{server::*, talk::*};
use std::net::TcpListener;
use std::net::TcpStream;
use std::sync::atomic::AtomicBool;
use std::time::{Duration, Instant};

/// Runs a call against a scripted server. Returns its result, the speaker audio and the screen.
fn run(script: impl FnOnce(TcpStream) + Send + 'static, mic: Vec<u8>) -> (Result<()>, Vec<u8>, String) {
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let client = TcpStream::connect(listener.local_addr().unwrap()).unwrap();
    let server = std::thread::spawn(move || script(listener.accept().unwrap().0));
    let (mut speaker, mut screen) = (vec![], vec![]);
    let result = call(
        client,
        ("VARF0", "Be Eimy."),
        || Ok((std::io::Cursor::new(mic), &mut speaker)),
        &mut screen,
    );
    server.join().unwrap();
    (result, speaker, String::from_utf8(screen).unwrap())
}

#[test]
fn a_call_sends_the_mic_plays_the_reply_and_reports_lag() {
    let script = |mut s: TcpStream| {
        let (kind, start) = read_frame(&mut s).unwrap();
        let start: serde_json::Value = serde_json::from_slice(&start).unwrap();
        assert_eq!((kind, start["voice"].as_str()), (START, Some("VARF0")));
        assert_eq!(start["prompt"], "Be Eimy.");
        write_frame(&mut s, READY, &[]).unwrap();
        for _ in 0..6 {
            assert_eq!(read_frame(&mut s).unwrap(), (AUDIO, vec![1; FRAME_BYTES]));
        }
        assert_eq!(read_frame(&mut s).unwrap().0, END);
        write_frame(&mut s, AUDIO, &[2; FRAME_BYTES]).unwrap();
        write_frame(&mut s, TEXT, b" hello").unwrap();
    };
    let (result, speaker, screen) = run(script, vec![1; FRAME_BYTES * 6]);
    result.unwrap();
    assert_eq!(speaker, vec![2; FRAME_BYTES]);
    assert!(screen.contains("[late: model 400 ms, playback 0 ms]"), "{screen}");
    assert!(screen.ends_with(" hello"), "{screen}");
}

#[test]
fn busy_and_failures_are_errors() {
    let busy = |mut s: TcpStream| {
        read_frame(&mut s).unwrap();
        write_frame(&mut s, BUSY, &[]).unwrap();
    };
    assert!(run(busy, vec![])
        .0
        .unwrap_err()
        .to_string()
        .contains("another call"));
    let fail = |mut s: TcpStream| {
        read_frame(&mut s).unwrap();
        write_frame(&mut s, READY, &[]).unwrap();
        read_frame(&mut s).unwrap();
        write_frame(&mut s, ERROR, b"boom").unwrap();
    };
    assert!(run(fail, vec![]).0.unwrap_err().to_string().contains("boom"));
}

fn free_port() -> u16 {
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    listener.local_addr().unwrap().port()
}

/// Not a check: the server that `connect` starts in the next test, by running this test binary.
#[test]
fn scripted_server() {
    let args: Vec<String> = std::env::args().collect();
    if let [.., flag, port] = &args[..] {
        if flag == "--port" {
            let _listener = TcpListener::bind(("127.0.0.1", port.parse().unwrap())).unwrap();
            std::thread::sleep(Duration::from_secs(60));
        }
    }
}

#[test]
fn connect_starts_a_server_only_when_none_is_up() {
    let (port, stop) = (free_port(), AtomicBool::new(false));
    let model = ["scripted_server", "--exact", "--"].map(String::from);
    let (_call, server) = connect(port, &model, &stop).unwrap();
    assert!(server.is_some());
    let (_again, second) = connect(port, &model, &stop).unwrap();
    assert!(second.is_none());
    drop(server);
    assert!(TcpStream::connect(("127.0.0.1", port)).is_err()); // stopped with the call
}

#[test]
fn connect_reports_a_server_that_fails_to_start() {
    let error = |model: &[String]| {
        let result = connect(free_port(), model, &AtomicBool::new(false));
        result.err().unwrap().to_string()
    };
    assert!(error(&["--no-such-option".into()]).contains("did not start"));
    assert!(error(&[]).contains("no model server on port"));
}

#[test]
fn playback_backlog_grows_when_early_and_restarts_after_a_gap() {
    let start = Instant::now();
    let at = |ms| start + Duration::from_millis(ms);
    let mut p = Playback(start);
    assert_eq!([p.add(at(0)), p.add(at(0)), p.add(at(80))], [0, 80, 80]);
    assert_eq!(p.add(at(1000)), 0);
}
