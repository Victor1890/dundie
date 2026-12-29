//! What the server runs on, how much memory it holds and its model, for the startup log and the live line.
//! A value that cannot be read prints as `unknown`: this must never stop the server.
use crate::model::{AUDIO_SAMPLING, MODEL, TEXT_SAMPLING};
use candle_core::Device;
use std::io::{stdout, IsTerminal, Write};
use std::process::Command;
use std::time::Duration;

const OS: &str = if cfg!(target_os = "macos") {
    r#"echo "macOS $(sw_vers -productVersion)""#
} else {
    r#". /etc/os-release && echo "$PRETTY_NAME""#
};
const TOTAL_KB: &str = if cfg!(target_os = "macos") {
    "echo $(($(sysctl -n hw.memsize) / 1024))"
} else {
    "awk '/^MemTotal:/ { print $2 }' /proc/meminfo"
};

// On macOS, ps leaves out memory that is compressed or swapped out.
const USED_KB: &str = if cfg!(target_os = "macos") {
    "footprint -f bytes $PPID | awk '/phys_footprint:/ { print int($2 / 1024) }'"
} else {
    "ps -o rss= -p $PPID"
};

pub fn report(device: &Device) -> String {
    let os = sh(OS).unwrap_or("unknown".into());
    let ((text_temp, text_k), (audio_temp, audio_k)) = (TEXT_SAMPLING, AUDIO_SAMPLING);
    format!(
        "OS       {os} ({})\n{}\nMemory   {} used by the server, {} total\n\
         Model    {MODEL}\n\
         Text     temperature {text_temp}, top_k {text_k}\n\
         Audio    temperature {audio_temp}, top_k {audio_k}",
        std::env::consts::ARCH,
        gpu(device),
        gb(kb(USED_KB)),
        gb(kb(TOTAL_KB)),
    )
}

/// Keeps one terminal line with the memory in use. Prints nothing when the output is not a terminal.
pub fn watch(device: Device) {
    if !stdout().is_terminal() {
        return;
    }
    let gpu = gpu_reader(&device);
    std::thread::spawn(move || loop {
        // The cursor waits on the empty line above the numbers, so an error message does not mix with them.
        // Line wrap is off while they print: a wrapped line would not be erased.
        let line = format!("\r\x1b[J\n\x1b[?7l{}\x1b[?7h\x1b[A\r", live(&gpu));
        let mut out = stdout();
        if out.write_all(line.as_bytes()).and_then(|_| out.flush()).is_err() {
            return;
        }
        std::thread::sleep(Duration::from_secs(2));
    });
}

pub fn live(gpu: &impl Fn() -> Option<(usize, usize)>) -> String {
    let place = if cfg!(feature = "cuda") { "card" } else { "GPU" };
    format!(
        "Now      {} used by the server, {} on the {place}",
        gb(kb(USED_KB)),
        gb(gpu().map(|(used, _)| used)),
    )
}

/// Reads the card's used and total bytes, other programs included. It asks `nvidia-smi`: a CUDA
/// context belongs to the model thread, so only the card's id is read from it, here.
#[cfg(feature = "cuda")]
pub fn gpu_reader(device: &Device) -> impl Fn() -> Option<(usize, usize)> + Send {
    // By UUID: CUDA and `nvidia-smi` can number the cards differently.
    let uuid = device
        .as_cuda_device()
        .ok()
        .and_then(|d| d.cuda_stream().context().uuid().ok());
    let id = uuid.map(|u| {
        let hex: String = u.bytes.iter().map(|&b| format!("{:02x}", b as u8)).collect();
        let part = |from, to| &hex[from..to];
        format!(
            "GPU-{}-{}-{}-{}-{}",
            part(0, 8),
            part(8, 12),
            part(12, 16),
            part(16, 20),
            part(20, 32)
        )
    });
    move || {
        let out = sh(&format!(
            "nvidia-smi -i {} --query-gpu=memory.used,memory.total --format=csv,noheader,nounits",
            id.as_ref()?
        ))?;
        let (used, total) = out.split_once(", ")?;
        let bytes = |mib: &str| Some(mib.parse::<usize>().ok()? << 20);
        Some((bytes(used)?, bytes(total)?))
    }
}

/// Used and usable bytes. Apple Silicon has no VRAM: the GPU takes its share of the main memory.
#[cfg(all(feature = "metal", not(feature = "cuda")))]
pub fn gpu_reader(device: &Device) -> impl Fn() -> Option<(usize, usize)> + Send {
    let device = device.clone();
    move || {
        let d = device.as_metal_device().ok()?;
        Some((d.current_allocated_size(), d.recommended_max_working_set_size()))
    }
}

#[cfg(not(any(feature = "cuda", feature = "metal")))]
pub fn gpu_reader(_: &Device) -> impl Fn() -> Option<(usize, usize)> + Send {
    || None
}

#[cfg(feature = "cuda")]
fn gpu(device: &Device) -> String {
    let name = device
        .as_cuda_device()
        .ok()
        .and_then(|d| d.cuda_stream().context().name().ok());
    let memory = gpu_reader(device)();
    format!(
        "GPU      {} (CUDA)\nVRAM     {} used on the card, {} total",
        name.unwrap_or("unknown".into()),
        gb(memory.map(|(used, _)| used)),
        gb(memory.map(|(_, total)| total)),
    )
}

#[cfg(not(any(feature = "cuda", feature = "metal")))]
fn gpu(_: &Device) -> String {
    "GPU      none, the model runs on the CPU".into()
}

#[cfg(all(feature = "metal", not(feature = "cuda")))]
fn gpu(device: &Device) -> String {
    let memory = gpu_reader(device)();
    format!(
        "GPU      {} (Metal)\nUnified  {} of the server's memory is on the GPU, {} usable by the GPU",
        sh("sysctl -n machdep.cpu.brand_string").unwrap_or("unknown".into()),
        gb(memory.map(|(used, _)| used)),
        gb(memory.map(|(_, usable)| usable)),
    )
}

fn sh(script: &str) -> Option<String> {
    let out = Command::new("sh").args(["-c", script]).output().ok()?;
    let text = String::from_utf8(out.stdout).ok()?.trim().to_string();
    (out.status.success() && !text.is_empty()).then_some(text)
}

fn kb(script: &str) -> Option<usize> {
    Some(sh(script)?.parse::<usize>().ok()? * 1024)
}

fn gb(bytes: Option<usize>) -> String {
    bytes.map_or("unknown".into(), |b| {
        format!("{:.1} GB", b as f64 / (1u64 << 30) as f64)
    })
}
