//! The setup and run scripts, with every outside tool stubbed: no GPU, no network, no build.
use std::fs;
use std::os::unix::fs::{symlink, PermissionsExt};
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};

const TOKEN: &str = "hf_secret_token_123";
/// `uname` on an Apple Silicon Mac.
const MAC: &str = "[ \"$1\" = -m ] && echo arm64 || echo Darwin";
const TOOLS: [(&str, &str); 5] = [
    ("uname", "echo Linux"),
    ("nvidia-smi", "echo 6144"),
    ("nvcc", ""),
    ("cargo", ""),
    ("curl", "exit 1"),
];

type Output = (bool, String, String); // success, stdout, stderr

/// A folder with a private PATH. Removed when dropped.
struct Sandbox(PathBuf);

impl Drop for Sandbox {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}

fn executable(path: &Path, body: &str) {
    fs::create_dir_all(path.parent().unwrap()).unwrap();
    fs::write(path, format!("#!/bin/sh\n{body}\n")).unwrap();
    fs::set_permissions(path, fs::Permissions::from_mode(0o755)).unwrap();
}

impl Sandbox {
    fn new(name: &str) -> Self {
        let dir = std::env::temp_dir().join(format!("server-duplex-rust-{}-{name}", std::process::id()));
        let _ = fs::remove_dir_all(&dir);
        fs::create_dir_all(dir.join("bin")).unwrap();
        for tool in "dirname head tr cat cut rm mv mkdir sha256sum".split(' ') {
            let real = ["/usr/bin", "/bin", "/sbin"].map(|d| Path::new(d).join(tool));
            let real = real.iter().find(|p| p.exists()).expect(tool);
            symlink(real, dir.join("bin").join(tool)).unwrap();
        }
        let s = Self(dir);
        for (tool, body) in TOOLS {
            s.stub(tool, body);
        }
        s
    }

    fn path(&self, name: &str) -> PathBuf {
        self.0.join(name)
    }

    fn stub(&self, tool: &str, body: &str) {
        self.without(tool);
        executable(&self.path("bin").join(tool), body);
    }

    fn without(&self, tool: &str) {
        let _ = fs::remove_file(self.path("bin").join(tool));
    }

    /// Runs bash with only the sandbox on PATH and its `vars` as the env file.
    fn bash(&self, args: &[&str], env: &[(&str, &str)]) -> Output {
        let out = Command::new("/bin/bash")
            .args(args)
            .env_clear()
            .env("PATH", self.path("bin"))
            .env("DUNDIE_ENV_FILE", self.path("vars"))
            .env("CARGO_TARGET_DIR", self.path("target"))
            .envs(env.iter().copied())
            .stdin(Stdio::null())
            .output()
            .unwrap();
        let text = |b| String::from_utf8(b).unwrap();
        (out.status.success(), text(out.stdout), text(out.stderr))
    }

    fn setup(&self) -> Output {
        let home = self.path("home");
        self.bash(&[&script("setup.sh")], &[("DUPLEX_HOME", home.to_str().unwrap())])
    }

    /// A finished setup whose server prints its arguments.
    fn install(&self) {
        executable(&self.path("target/release/server-duplex-rust"), "echo \"$@\"");
        for f in [
            "personaplex-7b-v1/tokenizer-e351c8d8-checkpoint125.safetensors",
            "personaplex-7b-v1-q4_k-GGUF/model-q4_k.gguf",
            "personaplex-7b-v1-q4_k-GGUF/voices/VARF0.gguf",
            "moshi-common/tokenizer_spm_32k_3.model",
        ] {
            let f = self.path("home/models").join(f);
            fs::create_dir_all(f.parent().unwrap()).unwrap();
            fs::write(f, "x").unwrap();
        }
    }
}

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

fn script(name: &str) -> String {
    format!("{}/scripts/{name}", env!("CARGO_MANIFEST_DIR"))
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
    assert!(!ok && err.contains("duplex/scripts/talk.py"), "{err}");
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

    executable(&s.path("target/release/server-duplex-rust"), "echo \"$@\"");
    let home = s.path("home");
    let (ok, out, err) = s.bash(&[&script("start.sh")], &[("DUPLEX_HOME", home.to_str().unwrap())]);
    assert!(ok, "{out}{err}");

    let (ok, out, err) = s.setup();
    assert!(ok && !out.contains("curl "), "{out}{err}");
    assert_eq!(out.matches("already downloaded").count(), 4);
}

#[test]
fn run_before_setup_names_the_setup_script() {
    let s = Sandbox::new("no-setup");
    let home = s.path("home");
    let home = ("DUPLEX_HOME", home.to_str().unwrap());
    let run = script("start.sh");
    let (ok, _, err) = s.bash(&[&run], &[home]);
    assert!(
        !ok && err.contains("server-duplex-rust/scripts/setup.sh"),
        "{err}"
    );
    s.install();
    let (ok, _, err) = s.bash(&[&run], &[home, ("DUPLEX_VOICE", "NATM1")]);
    assert!(!ok && err.contains("voices/NATM1.gguf is missing"), "{err}");
    fs::remove_file(s.path("home/models/moshi-common/tokenizer_spm_32k_3.model")).unwrap();
    let (ok, _, err) = s.bash(&[&run], &[home]);
    assert!(
        !ok && err.contains("tokenizer_spm_32k_3.model is missing") && err.contains("scripts/setup.sh"),
        "{err}"
    );
    s.without("nvidia-smi");
    assert!(s.bash(&[&run], &[home]).2.contains("NVIDIA GPU"));
}

#[test]
fn run_reads_the_env_file_and_the_shell_wins() {
    let s = Sandbox::new("run");
    s.install();
    let home = s.path("home");
    let home = home.display();
    let vars =
        format!("# c\nexport DUPLEX_PORT=\"4123\"\nDUPLEX_VOICE = VARF0 # note\nDUPLEX_HOME='{home}'\n");
    fs::write(s.path("vars"), vars).unwrap();
    let run = script("start.sh");
    let (ok, out, err) = s.bash(&[&run, "--seed", "7"], &[]);
    assert!(ok, "{err}");
    assert!(
        out.starts_with(&format!("--model-dir {home}/models --codec ")),
        "{out}"
    );
    assert!(out.ends_with("--port 4123 --seed 7\n"), "{out}");
    let (_, out, _) = s.bash(&[&run, "talk", "--mic", "m"], &[("DUPLEX_PORT", "4999")]);
    assert!(out.starts_with("talk --model-dir "), "{out}");
    assert!(out.ends_with("--port 4999 --voice VARF0 --mic m\n"), "{out}");
}

/// Runs a copy: the real folder may hold a set-up server and the owner's settings.
#[test]
fn the_default_env_file_and_models_are_in_the_project_folder() {
    let s = Sandbox::new("default");
    s.install();
    for name in ["start.sh", "load-env.sh"] {
        fs::create_dir_all(s.path("copy/scripts")).unwrap();
        fs::copy(script(name), s.path("copy/scripts").join(name)).unwrap();
    }
    fs::write(s.path("copy/.env"), "DUPLEX_PORT=4123\n").unwrap();
    fs::create_dir(s.path("copy/.cache")).unwrap();
    fs::rename(s.path("home"), s.path("copy/.cache/dundie-duplex")).unwrap();
    let run = s.path("copy/scripts/start.sh");
    let (ok, out, err) = s.bash(&[run.to_str().unwrap()], &[("DUNDIE_ENV_FILE", "")]);
    assert!(ok && out.ends_with("--port 4123\n"), "{out}{err}");
}

#[test]
fn the_env_file_parses_each_kind_of_line() {
    let s = Sandbox::new("parse");
    let probe = format!(
        "source {}; load_env_file \"$DUNDIE_ENV_FILE\"; printf %s \"$A\"",
        script("load-env.sh")
    );
    let load = |env: &[(&str, &str)]| {
        let (ok, out, err) = s.bash(&["-euc", &probe], env);
        assert!(ok, "{err}");
        out
    };
    assert_eq!(load(&[("A", "no file")]), "no file");
    for (line, want) in [
        ("A=plain", "plain"),
        ("export A=plain", "plain"),
        ("A=\"two words\"", "two words"),
        ("A='single'", "single"),
        ("A=hf_x # note", "hf_x"),
        ("A=a=b", "a=b"),
        ("  A = spaced", "spaced"),
    ] {
        fs::write(s.path("vars"), format!("# c\n\n{line}\n")).unwrap();
        assert_eq!(load(&[]), want, "{line}");
        assert_eq!(load(&[("A", "shell")]), "shell");
        assert_eq!(load(&[("A", "")]), ""); // set but empty still wins
    }
}

#[test]
fn the_env_file_is_never_executed() {
    let s = Sandbox::new("inject");
    let marker = s.path("pwned");
    fs::write(s.path("vars"), format!("A=$(echo x > {})\n", marker.display())).unwrap();
    let probe = format!(
        "source {}; load_env_file \"$DUNDIE_ENV_FILE\"; echo \"$A\"",
        script("load-env.sh")
    );
    let (ok, out, err) = s.bash(&["-c", &probe], &[]);
    assert!(ok && out.starts_with("$(echo x >"), "{out}{err}");
    assert!(!marker.exists());
}
