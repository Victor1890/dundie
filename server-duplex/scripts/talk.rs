//! Talk to the model server from the terminal: microphone in, speakers out, no backend or browser.
//! Linux only: PipeWire's WebRTC echo canceller keeps the model from hearing itself on speakers.
//! `start.sh talk` runs it.
use anyhow::{bail, ensure, Context, Result};
use server_duplex::server::{
    read_frame, write_frame, AUDIO, BUSY, END, ERROR, FORCE, FRAME_BYTES, READY, START, TEXT,
};
use std::io::{ErrorKind, Read, Write};
use std::net::{Shutdown, TcpStream};
use std::os::unix::process::CommandExt;
use std::process::{Child, Command, Stdio};
use std::sync::atomic::{AtomicBool, AtomicU64, Ordering};
use std::sync::Arc;
use std::time::{Duration, Instant};

const PROMPT: &str = include_str!("../../backend/app/prompts/teachers/eimy-duplex.txt");
const RESULT: &str = "I found it. The Lisbon music festival starts on the ninth of March, and tickets cost twelve euros for one day, or thirty euros for the weekend.";
const FRAME_MS: u64 = 80;
const LATE_MS: u64 = 400; // an interruption lands noticeably late
const MIC: &str = "dundie_mic";
const SPEAKER: &str = "dundie_speaker";
const USAGE: &str = "usage: talk [--port 4100] [--voice VARF0] [--prompt TEXT] \
[--mic SOURCE] [--speaker SINK] [--model-dir DIR]
The last one starts a model server when none is up.";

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

/// Runs a call on a connected socket until either side closes it.
fn call(mut s: TcpStream, voice: &str, prompt: &str, mic: Option<&str>, speaker: Option<&str>) -> Result<()> {
    s.set_nodelay(true)?;
    let start = serde_json::json!({ "voice": voice, "prompt": prompt }).to_string();
    write_frame(&mut s, START, start.as_bytes())?;
    match read_frame(&mut s)? {
        (READY, _) => {}
        (BUSY, _) => bail!("the model server is in another call"),
        (_, message) => bail!("the model server refused: {}", String::from_utf8_lossy(&message)),
    }
    // Only now: loading it removes the devices of any other talk, and sound recorded before the model
    // is ready would delay the whole call. Declared first, so dropped after the helpers that use it.
    let _echo = EchoCancel::load(mic, speaker)?;
    let mut recorder = Process::start(audio("parec", MIC).stdout(Stdio::piped()))?;
    let mut player = Process::start(audio("pacat", SPEAKER).stdin(Stdio::piped()))?;
    let mut mic = recorder.0.stdout.take().context("no microphone stream")?;
    let mut speaker = player.0.stdin.take().context("no speaker stream")?;
    println!("Connected. Talk, and interrupt it. Ctrl-C hangs up.\n");

    let captured = Arc::new(AtomicU64::new(0));
    // PROTOTYPE (#181): type a line and Eimy says it. 1 = waiting line, 2 = a result.
    println!("Type: 1 = waiting line, 2 = result, any text = say it, /stop, /timed /spaced /tight\n");
    let to_server = Arc::new(std::sync::Mutex::new(s.try_clone()?));
    let typed = to_server.clone();
    std::thread::spawn(move || {
        for line in std::io::stdin().lines().map_while(Result::ok) {
            let text = match line.trim() {
                "" => continue,
                "1" => "Let me look that up.",
                "2" => RESULT,
                other => other,
            };
            let mut to = typed.lock().unwrap();
            if !text.starts_with('/') {
                let _ = write_frame(&mut to, FORCE, b"/cool 0.2");
                if text.len() > 40 {
                    let _ = write_frame(&mut to, FORCE, format!("/prime {text}").as_bytes());
                }
            }
            let _ = write_frame(&mut to, FORCE, text.as_bytes());
        }
    });
    let count = captured.clone();
    std::thread::spawn(move || {
        let mut frame = vec![0; FRAME_BYTES];
        while mic.read_exact(&mut frame).is_ok() {
            count.fetch_add(1, Ordering::SeqCst);
            if write_frame(&mut to_server.lock().unwrap(), AUDIO, &frame).is_err() {
                std::mem::forget(mic); // closing it makes parec complain before it is stopped
                return;
            }
        }
        let _ = write_frame(&mut to_server.lock().unwrap(), END, &[]);
    });

    let (mut answered, mut late) = (0, false);
    let mut played = Instant::now(); // when the speaker will have played everything sent to it
    loop {
        let (kind, payload) = match read_frame(&mut s) {
            Ok(frame) => frame,
            Err(_) => return Ok(()), // hung up
        };
        match kind {
            AUDIO => {
                answered += 1;
                speaker.write_all(&payload).context("the speaker stopped")?;
                let now = Instant::now();
                let waiting = played.saturating_duration_since(now);
                played = now + waiting + Duration::from_millis(FRAME_MS);
                let waiting = waiting.as_millis() as u64;
                let model = captured.load(Ordering::SeqCst).saturating_sub(answered) * FRAME_MS;
                if (model + waiting >= LATE_MS) != late {
                    late = !late;
                    match late {
                        true => println!("\n[late: model {model} ms, playback {waiting} ms]"),
                        false => println!("\n[caught up]"),
                    }
                }
            }
            TEXT => print!("{}", String::from_utf8_lossy(&payload)),
            ERROR => bail!("the model server failed: {}", String::from_utf8_lossy(&payload)),
            _ => {}
        }
        std::io::stdout().flush()?;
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
        Command::new(std::env::current_exe()?.with_file_name("server-duplex"))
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

fn main() -> Result<()> {
    let mut args = std::env::args().skip(1);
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
            "--model-dir" => model.extend([flag, value]),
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
    println!("Loading the voice and prompt...");
    let result = call(socket, &voice, &prompt, mic.as_deref(), speaker.as_deref());
    if stop.load(Ordering::SeqCst) {
        println!("\nCall ended.");
        return Ok(());
    }
    result?;
    bail!("the model server closed the connection")
}
