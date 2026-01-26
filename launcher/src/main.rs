//! Doomsday Launcher - Self-extracting launcher for the fat binary.
//!
//! This is the entry point for the Doomsday fat binary. It handles:
//! - CLI argument parsing
//! - Archive detection and extraction
//! - Environment setup
//! - Execution of the appropriate component

use clap::{Parser, Subcommand};
use std::path::PathBuf;

mod archive;
mod config;
mod error;
mod extract;
mod runtime;

use error::LauncherResult;

/// Magic marker that indicates the start of the embedded archive.
pub const ARCHIVE_MARKER: &[u8] = b"__DOOMSDAY_ARCHIVE__";

/// Magic trailer that indicates the end of the fat binary.
pub const TRAILER_MAGIC: &[u8] = b"DOOMSDAY_END";

/// Size of the trailer: offset (8) + size (8) + magic (12) = 28 bytes
pub const TRAILER_SIZE: usize = 28;

/// Doomsday OS - AI Agents for the end of the world.
#[derive(Parser, Debug)]
#[command(name = "doomsday")]
#[command(author, version, about, long_about = None)]
#[command(propagate_version = true)]
pub struct Args {
    /// Path to the data directory containing models/ and zim/ subdirectories.
    #[arg(long, short = 'd', global = true)]
    pub data: Option<PathBuf>,

    /// Open web UI in browser instead of TUI.
    #[arg(long, short = 'w', global = true)]
    pub web: bool,

    /// Run in headless mode (API server only, no UI).
    #[arg(long, global = true)]
    pub headless: bool,

    /// Port for the API server.
    #[arg(long, short = 'p', default_value = "8000", global = true)]
    pub port: u16,

    /// Log level: debug, info, warning, error.
    #[arg(long, short = 'l', default_value = "info", global = true)]
    pub log_level: String,

    /// Skip starting Ollama (use external instance).
    #[arg(long, global = true)]
    pub skip_ollama: bool,

    /// Skip starting Kiwix (use external instance).
    #[arg(long, global = true)]
    pub skip_kiwix: bool,

    #[command(subcommand)]
    pub command: Option<Command>,
}

#[derive(Subcommand, Debug)]
pub enum Command {
    /// Run the API server only (headless mode).
    Serve {
        /// Port for the API server.
        #[arg(long, short = 'p', default_value = "8000")]
        port: u16,
    },

    /// Run the TUI client (connects to running API server).
    Tui {
        /// API server URL to connect to.
        #[arg(long, default_value = "http://localhost:8000")]
        api: String,
    },

    /// Extract the embedded archive to a directory.
    Extract {
        /// Output directory for extraction.
        #[arg(long, short = 'o', default_value = "./extracted")]
        output: PathBuf,
    },

    /// Show version information including embedded components.
    Version {
        /// Show verbose version information.
        #[arg(long, short = 'v')]
        verbose: bool,
    },
}

fn main() -> LauncherResult<()> {
    let args = Args::parse();

    // Handle subcommands first
    match &args.command {
        Some(Command::Version { verbose }) => {
            return runtime::show_version(*verbose);
        }
        Some(Command::Extract { output }) => {
            return extract::extract_to(output);
        }
        Some(Command::Serve { port }) => {
            return runtime::run_serve(&args, *port);
        }
        Some(Command::Tui { api }) => {
            return runtime::run_tui(&args, api);
        }
        None => {
            // Default: run everything
            return runtime::run_full(&args);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_constants() {
        assert_eq!(ARCHIVE_MARKER.len(), 20);
        assert_eq!(TRAILER_MAGIC.len(), 12);
        assert_eq!(TRAILER_SIZE, 28);
    }

    #[test]
    fn test_args_parse_minimal() {
        let args = Args::try_parse_from(["doomsday"]).unwrap();
        assert!(args.data.is_none());
        assert!(!args.web);
        assert!(!args.headless);
        assert_eq!(args.port, 8000);
    }

    #[test]
    fn test_args_parse_with_data() {
        let args = Args::try_parse_from(["doomsday", "--data", "/path/to/data"]).unwrap();
        assert_eq!(args.data, Some(PathBuf::from("/path/to/data")));
    }

    #[test]
    fn test_args_parse_web_mode() {
        let args = Args::try_parse_from(["doomsday", "--web", "--data", "./data"]).unwrap();
        assert!(args.web);
        assert!(!args.headless);
    }

    #[test]
    fn test_args_parse_headless_mode() {
        let args = Args::try_parse_from(["doomsday", "--headless", "--data", "./data"]).unwrap();
        assert!(args.headless);
        assert!(!args.web);
    }

    #[test]
    fn test_args_parse_serve_command() {
        let args = Args::try_parse_from(["doomsday", "serve", "--port", "9000"]).unwrap();
        match args.command {
            Some(Command::Serve { port }) => assert_eq!(port, 9000),
            _ => panic!("Expected Serve command"),
        }
    }

    #[test]
    fn test_args_parse_extract_command() {
        let args =
            Args::try_parse_from(["doomsday", "extract", "--output", "/tmp/out"]).unwrap();
        match args.command {
            Some(Command::Extract { output }) => {
                assert_eq!(output, PathBuf::from("/tmp/out"))
            }
            _ => panic!("Expected Extract command"),
        }
    }

    #[test]
    fn test_args_parse_tui_command() {
        let args = Args::try_parse_from([
            "doomsday",
            "tui",
            "--api-url",
            "http://localhost:9000",
        ])
        .unwrap();
        match args.command {
            Some(Command::Tui { api }) => {
                assert_eq!(api, "http://localhost:9000")
            }
            _ => panic!("Expected Tui command"),
        }
    }

    #[test]
    fn test_args_parse_version_command() {
        let args = Args::try_parse_from(["doomsday", "version", "--verbose"]).unwrap();
        match args.command {
            Some(Command::Version { verbose }) => assert!(verbose),
            _ => panic!("Expected Version command"),
        }
    }

    #[test]
    fn test_args_parse_log_level() {
        let args =
            Args::try_parse_from(["doomsday", "--log-level", "debug", "--data", "./data"])
                .unwrap();
        assert_eq!(args.log_level, "debug");
    }
}
