//! load-env.sh: how the env file is read.
mod common;

use common::{script, Sandbox};
use std::fs;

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
