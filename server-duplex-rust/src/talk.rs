//! Talk to the model server from the terminal: microphone in, speakers out, no backend or browser.
//! The Linux counterpart of `duplex/scripts/talk.py`. PipeWire's WebRTC echo canceller does what the
//! voice processing unit does on macOS: the model does not hear itself on speakers.
use crate::server::{read_frame, write_frame, AUDIO, BUSY, END, ERROR, FRAME_SAMPLES, READY, START, TEXT};
use anyhow::{bail, ensure, Context, Result};
use std::io::{ErrorKind, Read, Write};
use std::net::{Shutdown, TcpStream};
use std::os::unix::process::CommandExt;
use std::process::{Child, Command, Stdio};
use std::sync::atomic::{AtomicBool, AtomicU64, Ordering};
use std::sync::Arc;
use std::time::{Duration, Instant};

const PROMPT: &str = include_str!("../../backend/app/prompts/teachers/eimy-duplex.txt");
const FRAME_BYTES: usize = FRAME_SAMPLES * 4;
const FRAME_MS: u64 = 80;
const LATE_MS: u64 = 400; // an interruption lands noticeably late
const MIC: &str = "dundie_mic";
const SPEAKER: &str = "dundie_speaker";
const USAGE: &str = "usage: server-duplex-rust talk [--port 4100] [--voice VARF0] [--prompt TEXT] \
[--mic SOURCE] [--speaker SINK] [--model-dir DIR --codec FILE]
The last two start a model server when none is up.";

/// A helper process that ends with this value. Its own group, so Ctrl-C reaches only us.
struct Process(Child);

impl Process {
    fn start(command: &mut Command) -> Result<Self> {
        let name = command.get_program().to_string_lossy().into_owned();
        Ok(Self(
            command
                .process_group(0)
                .spawn()
                .with_context(|| format!("cannot start {name}"))?,
        ))
    }
}

impl Drop for Process {
    fn drop(&mut self) {
        let _ = self.0.kill();
        let _ = self.0.wait();
    }
}

fn pactl(args: &[&str]) -> Result<String> {
    let out = Command::new("pactl")
        .args(args)
        .output()
        .context("pactl not found: install PipeWire")?;
    ensure!(
        out.status.success(),
        "pactl {}: {}",
        args[0],
        String::from_utf8_lossy(&out.stderr).trim()
    );
    Ok(String::from_utf8(out.stdout)?.trim().to_string())
}

/// PipeWire's echo canceller: a virtual microphone and speaker in front of the real ones.
struct EchoCancel(String);

impl EchoCancel {
    fn load(mic: Option<&str>, speaker: Option<&str>) -> Result<Self> {
        // A killed run leaves its module behind.
        for line in pactl(&["list", "short", "modules"])?
            .lines()
            .filter(|l| l.contains(MIC))
        {
            pactl(&["unload-module", line.split('\t').next().unwrap_or_default()])?;
        }
        let mut args = vec![
            "load-module".to_string(),
            "module-echo-cancel".into(),
            "aec_method=webrtc".into(),
            format!("source_name={MIC}"),
            format!("sink_name={SPEAKER}"),
        ];
        args.extend(mic.map(|m| format!("source_master={m}")));
        args.extend(speaker.map(|s| format!("sink_master={s}")));
        let args: Vec<&str> = args.iter().map(String::as_str).collect();
        Ok(Self(pactl(&args).context("cannot start echo cancellation")?))
    }
}

impl Drop for EchoCancel {
    fn drop(&mut self) {
        let _ = pactl(&["unload-module", &self.0]);
    }
}

fn audio(program: &str, device: &str) -> Command {
    let mut c = Command::new(program);
    c.args([
        "--raw",
        "--format=float32le",
        "--rate=24000",
        "--channels=1",
        "--latency-msec=20",
    ]);
    c.arg(format!("--device={device}"));
    c
}

/// When the speaker will have played everything sent to it.
struct Playback(Instant);

impl Playback {
    /// Adds one frame. Returns the milliseconds of sound waiting before it.
    fn add(&mut self, now: Instant) -> u64 {
        let waiting = self.0.saturating_duration_since(now);
        self.0 = now + waiting + Duration::from_millis(FRAME_MS);
        waiting.as_millis() as u64
    }
}

/// Runs a call on a connected socket until either side closes it. `open` gives the microphone and the
/// speaker once the model is ready: sound recorded earlier would delay the whole call.
fn call<M: Read + Send + 'static, S: Write>(
    mut s: TcpStream,
    (voice, prompt): (&str, &str),
    open: impl FnOnce() -> Result<(M, S)>,
    mut screen: impl Write,
) -> Result<()> {
    s.set_nodelay(true)?;
    let start = serde_json::json!({ "voice": voice, "prompt": prompt }).to_string();
    write_frame(&mut s, START, start.as_bytes())?;
    match read_frame(&mut s)? {
        (READY, _) => {}
        (BUSY, _) => bail!("the model server is in another call"),
        (_, message) => bail!("the model server refused: {}", String::from_utf8_lossy(&message)),
    }
    let (mut mic, mut speaker) = open()?;
    writeln!(screen, "Connected. Talk, and interrupt it. Ctrl-C hangs up.\n")?;

    let captured = Arc::new(AtomicU64::new(0));
    let (mut to_server, count) = (s.try_clone()?, captured.clone());
    std::thread::spawn(move || {
        let mut frame = vec![0; FRAME_BYTES];
        while mic.read_exact(&mut frame).is_ok() {
            count.fetch_add(1, Ordering::SeqCst);
            if write_frame(&mut to_server, AUDIO, &frame).is_err() {
                std::mem::forget(mic); // closing it makes parec complain before it is stopped
                return;
            }
        }
        let _ = write_frame(&mut to_server, END, &[]);
    });

    let (mut answered, mut late, mut playback) = (0, false, Playback(Instant::now()));
    loop {
        let (kind, payload) = match read_frame(&mut s) {
            Ok(frame) => frame,
            Err(_) => return Ok(()), // hung up
        };
        match kind {
            AUDIO => {
                answered += 1;
                speaker.write_all(&payload).context("the speaker stopped")?;
                let waiting = playback.add(Instant::now());
                let model = captured.load(Ordering::SeqCst).saturating_sub(answered) * FRAME_MS;
                if (model + waiting >= LATE_MS) != late {
                    late = !late;
                    match late {
                        true => writeln!(screen, "\n[late: model {model} ms, playback {waiting} ms]")?,
                        false => writeln!(screen, "\n[caught up]")?,
                    }
                }
            }
            TEXT => write!(screen, "{}", String::from_utf8_lossy(&payload))?,
            ERROR => bail!("the model server failed: {}", String::from_utf8_lossy(&payload)),
            _ => {}
        }
        screen.flush()?;
    }
}

/// Connects. Starts a server first when none is up and the model files are known.
fn connect(port: u16, model: &[String], stop: &AtomicBool) -> Result<(TcpStream, Option<Process>)> {
    let refused = match TcpStream::connect(("127.0.0.1", port)) {
        Ok(s) => return Ok((s, None)),
        Err(e) => e,
    };
    if refused.kind() != ErrorKind::ConnectionRefused || model.is_empty() {
        bail!("no model server on port {port}: {refused}\n{USAGE}");
    }
    println!("Starting the model server...");
    let mut server = Process::start(
        Command::new(std::env::current_exe()?)
            .args(model)
            .args(["--port", &port.to_string()])
            .stdin(Stdio::null())
            .stdout(Stdio::null()),
    )?;
    // The port opens before the model loads, so the call waits for READY instead of polling.
    while !stop.load(Ordering::SeqCst) {
        if let Some(status) = server.0.try_wait()? {
            bail!("the model server did not start ({status})");
        }
        if let Ok(s) = TcpStream::connect(("127.0.0.1", port)) {
            return Ok((s, Some(server)));
        }
        std::thread::sleep(Duration::from_millis(200));
    }
    bail!("stopped")
}

pub fn main(mut args: impl Iterator<Item = String>) -> Result<()> {
    let (mut port, mut voice, mut prompt) = (4100, "VARF0".to_string(), PROMPT.trim().to_string());
    let (mut mic, mut speaker, mut model) = (None, None, vec![]);
    while let Some(flag) = args.next() {
        let value = args.next().context(USAGE)?;
        match flag.as_str() {
            "--port" => port = value.parse()?,
            "--voice" => voice = value,
            "--prompt" => prompt = value,
            "--mic" => mic = Some(value),
            "--speaker" => speaker = Some(value),
            "--model-dir" | "--codec" => model.extend([flag, value]),
            _ => bail!("unknown option {flag}\n{USAGE}"),
        }
    }
    let stop = Arc::new(AtomicBool::new(false));
    let (tell, hang_up) = std::sync::mpsc::channel::<TcpStream>();
    let stopped = stop.clone();
    ctrlc::set_handler(move || {
        stopped.store(true, Ordering::SeqCst);
        if let Ok(s) = hang_up.try_recv() {
            let _ = s.shutdown(Shutdown::Both);
        }
    })?;

    let (socket, _server) = connect(port, &model, &stop)?;
    tell.send(socket.try_clone()?)?;
    let _echo = EchoCancel::load(mic.as_deref(), speaker.as_deref())?;
    println!("Loading the voice and prompt...");
    let mut helpers = vec![];
    let open = || {
        let mut recorder = Process::start(audio("parec", MIC).stdout(Stdio::piped()))?;
        let mut player = Process::start(audio("pacat", SPEAKER).stdin(Stdio::piped()))?;
        let mic = recorder.0.stdout.take().context("no microphone stream")?;
        let speaker = player.0.stdin.take().context("no speaker stream")?;
        helpers.extend([recorder, player]);
        Ok((mic, speaker))
    };
    let result = call(socket, (&voice, &prompt), open, std::io::stdout());
    if stop.load(Ordering::SeqCst) {
        println!("\nCall ended.");
        return Ok(());
    }
    result?;
    bail!("the model server closed the connection")
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::net::TcpListener;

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
        let model = ["talk::tests::scripted_server", "--exact", "--"].map(String::from);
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
}
