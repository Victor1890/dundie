//! start.sh: what it needs, and the arguments it gives the server.
mod common;

use common::{script, Sandbox};
use std::fs;

#[test]
fn run_before_setup_names_the_setup_script() {
    let s = Sandbox::new("no-setup");
    let home = s.path("home");
    let home = ("DUPLEX_HOME", home.to_str().unwrap());
    let run = script("start.sh");
    let (ok, _, err) = s.bash(&[&run], &[home]);
    assert!(!ok && err.contains("server-duplex/scripts/setup.sh"), "{err}");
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
