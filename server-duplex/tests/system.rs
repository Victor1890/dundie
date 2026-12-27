//! The startup report and the live line: real values where they can be read, `unknown` where they cannot.
use candle_core::Device;
use server_duplex::{model::MODEL, system::gpu_reader, system::live, system::report};

#[test]
fn report_reads_the_machine_and_survives_a_missing_gpu() {
    let report = report(&Device::Cpu);
    let lines: Vec<_> = report.lines().collect();
    assert_eq!(lines.len(), 7, "{report}");
    assert!(
        lines[0].starts_with("OS ") && !lines[0].contains("unknown"),
        "{report}"
    );
    assert!(lines[1].starts_with("GPU "), "{report}");
    assert_eq!(lines[2].matches("unknown").count(), 2, "{report}");
    assert!(
        lines[3].starts_with("Memory ") && !lines[3].contains("unknown"),
        "{report}"
    );
    assert!(!lines[3].contains(", 0.0 GB"), "{report}");
    assert!(lines[4].ends_with(MODEL), "{report}");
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
