//! PersonaPlex model server in Rust. See README.md.
//! A library so that `tests/` can reach the code; `main.rs` is the program.
pub mod codec;
pub mod gguf;
pub mod model;
pub mod server;
pub mod talk;
pub mod tokenizer;
