#![forbid(unsafe_code)]
#![deny(
    unused_must_use,
    clippy::unwrap_used,
    clippy::expect_used,
    clippy::panic,
    clippy::todo,
    clippy::unimplemented,
    clippy::dbg_macro,
    clippy::redundant_clone,
    clippy::inefficient_to_string
)]

pub mod application;
pub mod domain;
pub mod infrastructure;
pub mod interfaces;
