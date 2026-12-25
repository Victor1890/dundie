//! PersonaPlex model server in Rust. See README.md.
mod codec;
mod gguf;
mod model;
mod server;
mod talk;
mod tokenizer;

use anyhow::{bail, Context, Result};
use candle_core::Device;
use std::{net::TcpListener, path::PathBuf};

const USAGE: &str =
    "usage: server-duplex-rust --model-dir DIR --codec FILE [--port 4100] [--context 750] [--codebooks 8] [--seed N]";

fn main() -> Result<()> {
    let (mut models, mut codec) = (None, None);
    let (mut port, mut context, mut codebooks, mut seed) = (4100u16, 750, 8, rand::random());
    let mut args = std::env::args().skip(1).peekable();
    if args.next_if(|a| a == "talk").is_some() {
        return talk::main(args);
    }
    while let Some(flag) = args.next() {
        let value = args.next().context(USAGE)?;
        match flag.as_str() {
            "--model-dir" => models = Some(PathBuf::from(value)),
            "--codec" => codec = Some(PathBuf::from(value)),
            "--port" => port = value.parse()?,
            "--context" => context = value.parse()?,
            "--codebooks" => codebooks = value.parse()?,
            "--seed" => seed = value.parse()?,
            _ => bail!("unknown option {flag}\n{USAGE}"),
        }
    }
    let options = model::Options {
        models: models.context(USAGE)?,
        codec: codec.context(USAGE)?,
        context,
        codebooks,
        seed,
    };
    let listener = TcpListener::bind(("127.0.0.1", port)).with_context(|| format!("port {port}"))?;
    let device = if cfg!(target_os = "macos") {
        Device::new_metal(0)?
    } else {
        Device::new_cuda(0)?
    };

    let engine = model::PersonaPlex::load(&options, &device)?;
    println!("listening on {}", listener.local_addr()?);
    server::serve(engine, listener)
}
