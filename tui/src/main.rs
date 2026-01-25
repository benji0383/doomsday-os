//! Doomsday TUI - Terminal User Interface for Doomsday OS
//!
//! A Rust-based TUI client for interacting with the Doomsday Agent Runtime API.

mod api;
mod app;
mod events;
mod ui;
mod widgets;

use anyhow::Result;
use clap::Parser;

#[derive(Parser, Debug)]
#[command(author, version, about = "Doomsday OS Terminal User Interface")]
struct Args {
    /// API server URL
    #[arg(short, long, default_value = "http://localhost:8000")]
    api_url: String,

    /// Kiwix server URL for opening in browser
    #[arg(short, long, default_value = "http://localhost:8080")]
    kiwix_url: String,

    /// Enable debug logging
    #[arg(short, long)]
    debug: bool,
}

#[tokio::main]
async fn main() -> Result<()> {
    let args = Args::parse();

    // Initialize logging
    let log_level = if args.debug { "debug" } else { "warn" };
    tracing_subscriber::fmt()
        .with_env_filter(log_level)
        .init();

    tracing::info!("Starting Doomsday TUI...");
    tracing::info!("API URL: {}", args.api_url);
    tracing::info!("Kiwix URL: {}", args.kiwix_url);

    // Create the application
    let mut app = app::App::new(&args.api_url, &args.kiwix_url)?;

    // Initialize - fetch data from API
    app.init().await?;

    // Initialize terminal
    let mut terminal = ratatui::init();

    // Run the application
    let result = app.run(&mut terminal).await;

    // Restore terminal
    ratatui::restore();

    // Return result
    result
}
