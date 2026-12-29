//! setup.sh: checks, build and pinned downloads.
mod common;

use common::{executable, script, Sandbox};
use std::fs;

const TOKEN: &str = "hf_secret_token_123";
/// `uname` on an Apple Silicon Mac.
const MAC: &str = "[ \"$1\" = -m ] && echo arm64 || echo Darwin";

/// Path and sha256 of each model file pinned in setup.sh.
fn pinned() -> Vec<(String, String)> {
    let text = fs::read_to_string(script("setup.sh")).unwrap();
    let entry = |line: &str| {
        let mut words = line.trim().trim_matches('"').split(' ').skip(1);
        let (path, sha) = (words.next()?, words.next()?);
        (sha.len() == 64).then(|| (path.to_string(), sha.to_string()))
    };
    text.lines().filter_map(entry).collect()
}

#[test]
fn setup_names_what_is_missing() {
    let s = Sandbox::new("missing");
    for (tool, message) in [
        ("nvcc", "nvcc not found"),
        ("nvidia-smi", "nvidia-smi not found"),
        ("cargo", "rustup.rs"),
    ] {
        s.without(tool);
        let (ok, _, err) = s.setup();
        assert!(!ok && err.contains(message), "{tool}: {err}");
    }
    s.stub("cargo", "");
    s.stub("nvidia-smi", "echo 4096");
    assert!(s.setup().2.contains("6 GB"));
    s.stub("nvidia-smi", "exit 9"); // no driver running
    assert!(s.setup().2.contains("found no NVIDIA GPU"));
    s.stub("uname", "echo x86_64"); // no such OS
    assert!(s.setup().2.contains("needs Linux or macOS"));
    s.stub("uname", "[ \"$1\" = -m ] && echo x86_64 || echo Darwin");
    assert!(s.setup().2.contains("Apple Silicon"));
}

#[test]
fn a_mac_needs_no_nvidia_tools_and_builds_with_metal() {
    let s = Sandbox::new("mac");
    s.stub("uname", MAC);
    s.without("nvidia-smi");
    s.without("nvcc");
    s.stub("cargo", "echo \"cargo $*\"");
    let (_, out, err) = s.setup();
    assert!(
        out.contains("cargo build --release --locked --no-default-features --features metal\n"),
        "{out}{err}"
    );
    assert!(err.contains("download failed"), "{err}"); // the shared part ran
    s.stub("cargo", "exit 1");
    let (ok, out, err) = s.setup();
    assert!(
        !ok && err.contains("the build failed") && !out.contains("get "),
        "{out}{err}"
    );

    s.install();
    let home = s.path("home");
    let home = ("DUPLEX_HOME", home.to_str().unwrap());
    let run = script("start.sh");
    let (ok, out, err) = s.bash(&[&run], &[home]);
    assert!(ok && out.ends_with("--port 4100\n"), "{out}{err}");
    let (ok, _, err) = s.bash(&[&run, "talk"], &[home]);
    assert!(!ok && err.contains("Linux only"), "{err}");
}

#[test]
fn setup_builds_and_shows_the_license_before_downloading() {
    let s = Sandbox::new("build");
    s.stub("cargo", "echo \"cargo $* in $PWD\"");
    s.stub("curl", "echo download; exit 1");
    let (ok, out, err) = s.setup();
    assert!(!ok && err.contains("download failed"), "{err}");
    let at = |text: &str| out.find(text).unwrap_or_else(|| panic!("no {text}: {out}"));
    assert!(at("NVIDIA Open Model License") < at("download\n"));
    at(&format!(
        "cargo build --release --locked in {}",
        env!("CARGO_MANIFEST_DIR")
    ));
}

#[test]
fn the_token_reaches_curl_on_stdin_only() {
    let s = Sandbox::new("token");
    s.stub("curl", "echo \"args $*\"; echo \"stdin $(cat)\"; exit 1");
    let (_, out, _) = s.setup();
    assert!(!out.contains("Bearer") && !out.contains("-K -"), "{out}");
    fs::write(s.path("vars"), format!("HF_TOKEN={TOKEN}\n")).unwrap();
    let (_, out, err) = s.setup();
    let sent = format!("stdin header = \"Authorization: Bearer {TOKEN}\"");
    assert!(out.contains(&sent), "{out}");
    let leaks = |l: &&str| l.contains(TOKEN) && !l.starts_with("stdin ");
    assert!(out.lines().chain(err.lines()).find(leaks).is_none());
}

#[test]
fn a_bad_download_is_removed() {
    let s = Sandbox::new("checksum");
    s.stub(
        "curl",
        "while [ $# -gt 0 ]; do [ \"$1\" = -o ] && echo bad > \"$2\"; shift; done",
    );
    s.stub("shasum", "echo from-shasum");
    for got in ["got 1d", "got from-shasum"] {
        let (ok, _, err) = s.setup();
        assert!(
            !ok && err.contains("checksum mismatch") && err.contains(got),
            "{err}"
        );
        let dir = s.path("home/models/personaplex-7b-v1-q4_k-GGUF");
        assert_eq!(fs::read_dir(dir).unwrap().count(), 0);
        s.without("sha256sum"); // older macOS
    }
}

#[test]
fn a_finished_setup_starts_and_downloads_nothing_again() {
    let s = Sandbox::new("full");
    let files = pinned();
    assert_eq!(files.len(), 4);
    let hashes: String = files
        .iter()
        .map(|(path, sha)| format!("*/{path}) echo {sha};;\n"))
        .collect();
    s.stub("sha256sum", &format!("case \"$1\" in\n{hashes}esac"));
    s.stub(
        "curl",
        "echo \"curl $*\"; while [ $# -gt 0 ]; do [ \"$1\" = -o ] && echo x > \"$2\"; shift; done",
    );
    let (ok, out, err) = s.setup();
    assert!(ok, "{out}{err}");
    let urls: Vec<&str> = out.lines().filter(|l| l.starts_with("curl ")).collect();
    assert_eq!(urls.len(), 4);
    for url in urls {
        let revision = url.split("/resolve/").nth(1).unwrap().split('/').next().unwrap();
        assert!(revision.len() == 40, "not a pinned revision: {url}");
    }

    executable(&s.path("target/release/server-duplex"), "echo \"$@\"");
    let home = s.path("home");
    let (ok, out, err) = s.bash(&[&script("start.sh")], &[("DUPLEX_HOME", home.to_str().unwrap())]);
    assert!(ok, "{out}{err}");

    let (ok, out, err) = s.setup();
    assert!(ok && !out.contains("curl "), "{out}{err}");
    assert_eq!(out.matches("already downloaded").count(), 4);
}

/// compose.yaml downloads in a container that has no GPU, no cargo and no nvcc.
#[test]
fn setup_models_downloads_without_building() {
    let s = Sandbox::new("models-only");
    for tool in ["nvidia-smi", "nvcc", "cargo", "uname"] {
        s.without(tool);
    }
    let home = s.path("home");
    let (ok, out, err) = s.bash(
        &[&script("setup.sh"), "models"],
        &[("DUPLEX_HOME", home.to_str().unwrap())],
    );
    assert!(
        !ok && out.contains("get model-q4_k.gguf") && err.contains("download failed"),
        "{out}{err}"
    );
    assert!(out.contains("NVIDIA Open Model License"), "{out}");
}
