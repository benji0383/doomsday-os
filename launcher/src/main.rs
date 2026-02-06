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
mod data_archive;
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
    pub command: Command,
}

#[derive(Subcommand, Debug)]
pub enum Command {
    /// Start the API server in headless mode (for systemd services).
    ///
    /// This runs all backend services (Ollama, Kiwix, FastAPI) without launching any UI.
    /// Use `doomsday tui` to connect to a running server.
    Serve,

    /// Run the TUI client (connects to running API server).
    Tui {
        /// API server URL to connect to.
        #[arg(long, default_value = "http://localhost:8000")]
        api: String,

        /// Kiwix server URL.
        #[arg(long, default_value = "http://localhost:8080")]
        kiwix: String,
    },

    /// Extract the embedded archive to a directory.
    Extract {
        /// Output directory for extraction (defaults to cache directory).
        #[arg(long, short = 'o')]
        output: Option<PathBuf>,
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

    // Handle subcommands
    match &args.command {
        Command::Version { verbose } => {
            return runtime::show_version(*verbose);
        }
        Command::Extract { output } => {
            // Use specified output or default to cache directory
            let target_dir = match output {
                Some(path) => path.clone(),
                None => config::get_cache_dir(extract::VERSION)?,
            };
            return extract::extract_to(&target_dir);
        }
        Command::Serve => {
            // serve always runs in headless mode using the global port
            return runtime::run_serve(&args);
        }
        Command::Tui { api, kiwix } => {
            return runtime::run_tui(&args, api, kiwix);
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
        // Now requires a subcommand - serve is the simplest
        let args = Args::try_parse_from(["doomsday", "serve"]).unwrap();
        assert!(args.data.is_none());
        assert!(!args.web);
        assert_eq!(args.port, 8000);
        match args.command {
            Command::Serve => {}
            _ => panic!("Expected Serve command"),
        }
    }

    #[test]
    fn test_args_parse_no_subcommand_fails() {
        // Without a subcommand, parsing should fail
        let result = Args::try_parse_from(["doomsday"]);
        assert!(result.is_err());
    }

    #[test]
    fn test_args_parse_with_data() {
        let args = Args::try_parse_from(["doomsday", "serve", "--data", "/path/to/data"]).unwrap();
        assert_eq!(args.data, Some(PathBuf::from("/path/to/data")));
        match args.command {
            Command::Serve => {}
            _ => panic!("Expected Serve command"),
        }
    }

    #[test]
    fn test_args_parse_web_mode() {
        let args =
            Args::try_parse_from(["doomsday", "serve", "--web", "--data", "./data"]).unwrap();
        assert!(args.web);
        match args.command {
            Command::Serve => {}
            _ => panic!("Expected Serve command"),
        }
    }

    #[test]
    fn test_args_parse_serve_command() {
        let args = Args::try_parse_from(["doomsday", "serve"]).unwrap();
        match args.command {
            Command::Serve => {}
            _ => panic!("Expected Serve command"),
        }
    }

    #[test]
    fn test_args_parse_serve_with_global_port() {
        let args = Args::try_parse_from(["doomsday", "--port", "9000", "serve"]).unwrap();
        assert_eq!(args.port, 9000);
        match args.command {
            Command::Serve => {}
            _ => panic!("Expected Serve command"),
        }
    }

    #[test]
    fn test_args_parse_extract_command() {
        let args = Args::try_parse_from(["doomsday", "extract", "--output", "/tmp/out"]).unwrap();
        match args.command {
            Command::Extract { output } => {
                assert_eq!(output, Some(PathBuf::from("/tmp/out")))
            }
            _ => panic!("Expected Extract command"),
        }
    }

    #[test]
    fn test_args_parse_extract_command_default() {
        let args = Args::try_parse_from(["doomsday", "extract"]).unwrap();
        match args.command {
            Command::Extract { output } => {
                assert_eq!(output, None)
            }
            _ => panic!("Expected Extract command"),
        }
    }

    #[test]
    fn test_args_parse_tui_command() {
        let args = Args::try_parse_from([
            "doomsday",
            "tui",
            "--api",
            "http://localhost:9000",
            "--kiwix",
            "http://localhost:8888",
        ])
        .unwrap();
        match args.command {
            Command::Tui { api, kiwix } => {
                assert_eq!(api, "http://localhost:9000");
                assert_eq!(kiwix, "http://localhost:8888");
            }
            _ => panic!("Expected Tui command"),
        }
    }

    #[test]
    fn test_args_parse_version_command() {
        let args = Args::try_parse_from(["doomsday", "version", "--verbose"]).unwrap();
        match args.command {
            Command::Version { verbose } => assert!(verbose),
            _ => panic!("Expected Version command"),
        }
    }

    #[test]
    fn test_args_parse_log_level() {
        let args = Args::try_parse_from([
            "doomsday",
            "serve",
            "--log-level",
            "debug",
            "--data",
            "./data",
        ])
        .unwrap();
        assert_eq!(args.log_level, "debug");
        match args.command {
            Command::Serve => {}
            _ => panic!("Expected Serve command"),
        }
    }
}
