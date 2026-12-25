//! What the server runs on, how much memory it holds and its model, for the startup log.
//! A value that cannot be read prints as `unknown`: this must never stop the server.
use crate::model::{AUDIO_SAMPLING, MODEL, TEXT_SAMPLING};
use candle_core::Device;
use std::process::Command;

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

/// CUDA counts the whole card, so other programs are in the number too.
#[cfg(feature = "cuda")]
fn gpu(device: &Device) -> String {
    let context = device
        .as_cuda_device()
        .ok()
        .map(|d| d.cuda_stream().context().clone());
    let name = context.as_ref().and_then(|c| c.name().ok());
    let memory = context.and_then(|c| c.mem_get_info().ok());
    format!(
        "GPU      {} (CUDA)\nVRAM     {} used on the card, {} total",
        name.unwrap_or("unknown".into()),
        gb(memory.map(|(free, total)| total - free)),
        gb(memory.map(|(_, total)| total)),
    )
}

/// Apple Silicon has no VRAM: the GPU takes its share of the main memory.
#[cfg(not(feature = "cuda"))]
fn gpu(device: &Device) -> String {
    let metal = device.as_metal_device().ok();
    #[cfg(feature = "metal")]
    let memory = metal.map(|d| (d.current_allocated_size(), d.recommended_max_working_set_size()));
    #[cfg(not(feature = "metal"))]
    let memory: Option<(usize, usize)> = metal.and(None);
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
