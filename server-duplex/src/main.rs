//! The program: flags and startup.
use anyhow::{bail, Context, Result};
use candle_core::Device;
use server_duplex::{model, server, system};
use std::{net::TcpListener, path::PathBuf};

const USAGE: &str = "usage: server-duplex --model-dir DIR [--port 4100] [--seed N]";

fn main() -> Result<()> {
    let mut models = None;
    let (mut port, mut seed) = (4100u16, rand::random());
    let mut args = std::env::args().skip(1);
    while let Some(flag) = args.next() {
        let value = args.next().context(USAGE)?;
        match flag.as_str() {
            "--model-dir" => models = Some(PathBuf::from(value)),
            "--port" => port = value.parse()?,
            "--seed" => seed = value.parse()?,
            _ => bail!("unknown option {flag}\n{USAGE}"),
        }
    }
    let models = models.context(USAGE)?;
    let listener = TcpListener::bind(("127.0.0.1", port)).with_context(|| format!("port {port}"))?;
    let device = if cfg!(target_os = "macos") {
        Device::new_metal(0)?
    } else {
        Device::new_cuda(0)?
    };

    let engine = model::PersonaPlex::load(&models, seed, &device)?;
    println!("{}", system::report(&device));
    println!("Listening on {}", listener.local_addr()?);
    system::watch(device);
    server::serve(engine, listener)
}
