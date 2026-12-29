//! The startup report and the live line: real values where they can be read, `unknown` where they cannot.
use candle_core::Device;
use server_duplex::{model::MODEL, system::gpu_reader, system::live, system::report};

#[test]
fn report_reads_the_machine_and_survives_a_missing_gpu() {
    let report = report(&Device::Cpu);
    let lines: Vec<_> = report.lines().collect();
    // A build without a GPU has no line for its memory.
    let gpu = usize::from(cfg!(any(feature = "cuda", feature = "metal")));
    assert_eq!(lines.len(), 6 + gpu, "{report}");
    assert!(
        lines[0].starts_with("OS ") && !lines[0].contains("unknown"),
        "{report}"
    );
    assert!(lines[1].starts_with("GPU "), "{report}");
    // Without a device: both memory values, and the name too on CUDA. A Mac reads the name from the system.
    let unknown = 2 * gpu + usize::from(cfg!(feature = "cuda"));
    assert_eq!(report.matches("unknown").count(), unknown, "{report}");
    let memory = lines[2 + gpu];
    assert!(memory.starts_with("Memory "), "{report}");
    assert!(!memory.contains(", 0.0 GB"), "{report}");
    assert!(lines[3 + gpu].ends_with(MODEL), "{report}");
}

#[test]
fn live_line_reads_the_memory_and_survives_a_missing_gpu() {
    let line = live(&gpu_reader(&Device::Cpu));
    assert_eq!(line.lines().count(), 1, "{line}");
    assert!(
        line.starts_with("Now ") && line.contains(" GB used by the server"),
        "{line}"
    );
    assert_eq!(line.matches("unknown").count(), 1, "{line}");
}
