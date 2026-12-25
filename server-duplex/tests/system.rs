//! The startup report: real values where they can be read, `unknown` where they cannot.
use candle_core::Device;
use server_duplex::system::report;

#[test]
fn report_reads_the_machine_and_survives_a_missing_gpu() {
    let report = report(&Device::Cpu);
    let lines: Vec<_> = report.lines().collect();
    assert_eq!(lines.len(), 4, "{report}");
    assert!(
        lines[0].starts_with("os ") && !lines[0].contains("unknown"),
        "{report}"
    );
    assert!(lines[1].starts_with("gpu "), "{report}");
    assert_eq!(lines[2].matches("unknown").count(), 2, "{report}");
    assert!(
        lines[3].starts_with("memory ") && !lines[3].contains("unknown"),
        "{report}"
    );
    assert!(!lines[3].contains(", 0.0 GB"), "{report}");
}
