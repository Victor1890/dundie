//! A sandbox for the scripts, with every outside tool stubbed: no GPU, no network, no build.
#![allow(dead_code)] // each test file uses only part of it
use std::fs;
use std::os::unix::fs::{symlink, PermissionsExt};
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};

const TOOLS: [(&str, &str); 5] = [
    ("uname", "echo Linux"),
    ("nvidia-smi", "echo 6144"),
    ("nvcc", ""),
    ("cargo", ""),
    ("curl", "exit 1"),
];

pub type Output = (bool, String, String); // success, stdout, stderr

/// A folder with a private PATH. Removed when dropped.
pub struct Sandbox(PathBuf);

impl Drop for Sandbox {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}

pub fn executable(path: &Path, body: &str) {
    fs::create_dir_all(path.parent().unwrap()).unwrap();
    fs::write(path, format!("#!/bin/sh\n{body}\n")).unwrap();
    fs::set_permissions(path, fs::Permissions::from_mode(0o755)).unwrap();
}

impl Sandbox {
    pub fn new(name: &str) -> Self {
        let dir = std::env::temp_dir().join(format!("server-duplex-{}-{name}", std::process::id()));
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

    pub fn path(&self, name: &str) -> PathBuf {
        self.0.join(name)
    }

    pub fn stub(&self, tool: &str, body: &str) {
        self.without(tool);
        executable(&self.path("bin").join(tool), body);
    }

    pub fn without(&self, tool: &str) {
        let _ = fs::remove_file(self.path("bin").join(tool));
    }

    /// Runs bash with only the sandbox on PATH and its `vars` as the env file.
    pub fn bash(&self, args: &[&str], env: &[(&str, &str)]) -> Output {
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

    pub fn setup(&self) -> Output {
        let home = self.path("home");
        self.bash(&[&script("setup.sh")], &[("DUPLEX_HOME", home.to_str().unwrap())])
    }

    /// A finished setup whose programs print their arguments.
    pub fn install(&self) {
        executable(&self.path("target/release/server-duplex"), "echo \"$@\"");
        executable(&self.path("target/release/talk"), "echo \"talk $@\"");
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

pub fn script(name: &str) -> String {
    format!("{}/scripts/{name}", env!("CARGO_MANIFEST_DIR"))
}
