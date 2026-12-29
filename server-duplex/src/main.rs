//! The program: flags and startup.
use anyhow::{bail, Context, Result};
use candle_core::Device;
use server_duplex::{model, server, system};
use std::{net::TcpListener, path::PathBuf};

const USAGE: &str = "usage: server-duplex --model-dir DIR [--host 127.0.0.1] [--port 4100] [--seed N]";

fn main() -> Result<()> {
    let mut models = None;
    let mut host = "127.0.0.1".to_string();
    let (mut port, mut seed) = (4100u16, rand::random());
    let mut args = std::env::args().skip(1);
    while let Some(flag) = args.next() {
        let value = args.next().context(USAGE)?;
        match flag.as_str() {
            "--model-dir" => models = Some(PathBuf::from(value)),
            "--host" => host = value,
            "--port" => port = value.parse()?,
            "--seed" => seed = value.parse()?,
            _ => bail!("unknown option {flag}\n{USAGE}"),
        }
    }
    let models = models.context(USAGE)?;
    let listener = TcpListener::bind((host.as_str(), port)).with_context(|| format!("{host}:{port}"))?;
    let device = if cfg!(feature = "cuda") {
        Device::new_cuda(0)?
    } else if cfg!(feature = "metal") {
        Device::new_metal(0)?
    } else {
        Device::Cpu
    };

    let engine = model::PersonaPlex::load(&models, seed, &device)?;
    println!("{}", system::report(&device));
    println!("Listening on {}", listener.local_addr()?);
    system::watch(device);
    server::serve(engine, listener)
}
