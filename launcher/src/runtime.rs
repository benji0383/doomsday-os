//! Runtime execution for the Doomsday launcher.
//!
//! Handles executing the various components:
//! - Full mode (supervisor + all services)
//! - Serve mode (API server only)
//! - TUI mode (TUI client only)

use std::os::unix::process::CommandExt;
use std::path::PathBuf;
use std::process::Command;

use crate::archive::is_fat_binary;
use crate::config::{validate_data_dir, LauncherEnv};
use crate::data_archive::resolve_data_path;
use crate::error::{LauncherError, LauncherResult};
use crate::extract::{get_extraction_dir, VERSION};
use crate::Args;

/// Show version information.
pub fn show_version(verbose: bool) -> LauncherResult<()> {
    println!("Doomsday v{}", VERSION);

    if verbose {
        println!();
        println!("Build information:");
        println!(
            "  Fat binary: {}",
            if is_fat_binary() {
                "yes"
            } else {
                "no (development mode)"
            }
        );

        if is_fat_binary() {
            match get_extraction_dir() {
                Ok(dir) => println!("  Extraction dir: {}", dir.display()),
                Err(_) => println!("  Extraction dir: (not extracted)"),
            }
        }

        // TODO: Read component versions from manifest in fat binary
        println!();
        println!("Components:");
        println!("  Python: 3.12.x (python-build-standalone)");
        println!("  Ollama: embedded");
        println!("  kiwix-tools: embedded");
    }

    Ok(())
}

/// Run the full Doomsday system (supervisor + all services).
pub fn run_full(args: &Args) -> LauncherResult<()> {
    // IMPORTANT: Extract fat binary FIRST before resolving data path.
    // The fat binary extraction deletes the entire cache directory,
    // so if we extract data first, it will be deleted by the fat binary extraction.
    let extraction_dir = if is_fat_binary() {
        Some(get_extraction_dir()?)
    } else {
        None
    };

    // Resolve the data path (handles archives, cached data, and directories)
    let data_path = resolve_data_path(args.data.as_ref())?;

    // Validate data directory
    validate_data_dir(&data_path)?;

    // Determine if we're running from a fat binary or development mode
    if let Some(extraction_dir) = extraction_dir {
        run_full_fat_binary(args, &data_path, extraction_dir)
    } else {
        run_full_development(args, &data_path)
    }
}

/// Run full system from fat binary.
fn run_full_fat_binary(
    args: &Args,
    data_path: &PathBuf,
    extraction_dir: PathBuf,
) -> LauncherResult<()> {
    // Set up environment
    let env = LauncherEnv::new(extraction_dir.clone(), data_path.clone());
    env.apply();

    // Execute the Python supervisor
    // Use `python -m doomsday` which runs __main__.py in the doomsday package
    let python_bin = extraction_dir.join("python/bin/python3");

    // Check if Python binary exists
    if !python_bin.exists() {
        return Err(LauncherError::ComponentNotFound {
            component: format!(
                "Python runtime (expected at {}). This fat binary was built without Python bundled.",
                python_bin.display()
            ),
        });
    }

    let mut cmd = Command::new(&python_bin);
    cmd.arg("-m").arg("doomsday");
    cmd.arg("run");
    cmd.arg(data_path);

    if args.web {
        cmd.arg("--web");
    }
    cmd.arg("--port").arg(args.port.to_string());
    cmd.arg("--log-level").arg(&args.log_level);

    if args.skip_ollama {
        cmd.arg("--skip-ollama");
    }
    if args.skip_kiwix {
        cmd.arg("--skip-kiwix");
    }

    // exec replaces the current process
    let err = cmd.exec();
    Err(LauncherError::ExecutionFailed {
        component: "python supervisor".to_string(),
        reason: err.to_string(),
    })
}

/// Run full system in development mode (using system Python).
fn run_full_development(args: &Args, data_path: &PathBuf) -> LauncherResult<()> {
    eprintln!("Running in development mode (not a fat binary)");
    eprintln!("Use 'doomsday run' from the Python CLI instead.");
    eprintln!();
    eprintln!("Equivalent command:");

    let mut cmd_str = format!("uv run doomsday run {}", data_path.display());
    if args.web {
        cmd_str.push_str(" --web");
    }
    cmd_str.push_str(&format!(" --port {}", args.port));
    cmd_str.push_str(&format!(" --log-level {}", args.log_level));

    eprintln!("  {}", cmd_str);

    // In development mode, exec into Python using uv
    let mut cmd = Command::new("uv");
    cmd.arg("run");
    cmd.arg("doomsday");
    cmd.arg("run");
    cmd.arg(data_path);

    if args.web {
        cmd.arg("--web");
    }
    cmd.arg("--port").arg(args.port.to_string());
    cmd.arg("--log-level").arg(&args.log_level);

    if args.skip_ollama {
        cmd.arg("--skip-ollama");
    }
    if args.skip_kiwix {
        cmd.arg("--skip-kiwix");
    }

    let err = cmd.exec();
    Err(LauncherError::ExecutionFailed {
        component: "python (development)".to_string(),
        reason: err.to_string(),
    })
}

/// Run the API server only (always headless mode).
pub fn run_serve(args: &Args) -> LauncherResult<()> {
    // IMPORTANT: Extract fat binary FIRST before resolving data path.
    // The fat binary extraction deletes the entire cache directory,
    // so if we extract data first, it will be deleted by the fat binary extraction.
    let extraction_dir = if is_fat_binary() {
        Some(get_extraction_dir()?)
    } else {
        None
    };

    // Resolve the data path (handles archives, cached data, and directories)
    let data_path = resolve_data_path(args.data.as_ref())?;

    validate_data_dir(&data_path)?;

    if let Some(extraction_dir) = extraction_dir {
        let env = LauncherEnv::new(extraction_dir.clone(), data_path.clone());
        env.apply();

        let python_bin = extraction_dir.join("python/bin/python3");

        // Check if Python binary exists
        if !python_bin.exists() {
            return Err(LauncherError::ComponentNotFound {
                component: format!(
                    "Python runtime (expected at {}). This fat binary was built without Python bundled.",
                    python_bin.display()
                ),
            });
        }

        // Use `python -m doomsday` which runs __main__.py in the doomsday package
        let mut cmd = Command::new(&python_bin);
        cmd.arg("-m").arg("doomsday");
        cmd.arg("run");
        cmd.arg(&data_path);
        cmd.arg("--headless"); // serve is always headless
        cmd.arg("--port").arg(args.port.to_string());
        cmd.arg("--log-level").arg(&args.log_level);

        if args.skip_ollama {
            cmd.arg("--skip-ollama");
        }
        if args.skip_kiwix {
            cmd.arg("--skip-kiwix");
        }

        let err = cmd.exec();
        Err(LauncherError::ExecutionFailed {
            component: "python server".to_string(),
            reason: err.to_string(),
        })
    } else {
        // Development mode
        eprintln!("Running server in development mode (always headless)");

        let mut cmd = Command::new("uv");
        cmd.arg("run");
        cmd.arg("doomsday");
        cmd.arg("run");
        cmd.arg(&data_path);
        cmd.arg("--headless"); // serve is always headless
        cmd.arg("--port").arg(args.port.to_string());
        cmd.arg("--log-level").arg(&args.log_level);

        if args.skip_ollama {
            cmd.arg("--skip-ollama");
        }
        if args.skip_kiwix {
            cmd.arg("--skip-kiwix");
        }

        let err = cmd.exec();
        Err(LauncherError::ExecutionFailed {
            component: "python (development)".to_string(),
            reason: err.to_string(),
        })
    }
}

/// Run the TUI client (connects to a running server).
pub fn run_tui(_args: &Args, api: &str, kiwix: &str) -> LauncherResult<()> {
    if is_fat_binary() {
        let extraction_dir = get_extraction_dir()?;
        let tui_bin = extraction_dir.join("bin/doomsday-tui");

        if !tui_bin.exists() {
            return Err(LauncherError::ComponentNotFound {
                component: "doomsday-tui".to_string(),
            });
        }

        let mut cmd = Command::new(&tui_bin);
        cmd.arg("--api-url").arg(api);
        cmd.arg("--kiwix-url").arg(kiwix);

        let err = cmd.exec();
        Err(LauncherError::ExecutionFailed {
            component: "TUI".to_string(),
            reason: err.to_string(),
        })
    } else {
        // Development mode - run the pre-built TUI binary if available
        eprintln!("Running TUI in development mode");

        // Try to find the TUI binary relative to the workspace root
        // Paths are relative to where the binary is run from (project root or launcher/)
        let paths_to_try = [
            "tui/target/release/doomsday-tui",    // From project root
            "../tui/target/release/doomsday-tui", // From launcher/ dir
            "tui/target/debug/doomsday-tui",      // From project root (debug)
            "../tui/target/debug/doomsday-tui",   // From launcher/ dir (debug)
        ];

        let tui_bin = paths_to_try
            .iter()
            .find(|p| std::path::Path::new(p).exists())
            .ok_or_else(|| {
                eprintln!("TUI binary not found. Build it first:");
                eprintln!("  cd tui && cargo build --release");
                eprintln!("Or use: make tui");
                LauncherError::ComponentNotFound {
                    component: "doomsday-tui".to_string(),
                }
            })?;

        let mut cmd = Command::new(tui_bin);
        cmd.arg("--api-url").arg(api);
        cmd.arg("--kiwix-url").arg(kiwix);

        let err = cmd.exec();
        Err(LauncherError::ExecutionFailed {
            component: "TUI (development)".to_string(),
            reason: err.to_string(),
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_show_version() {
        // Just ensure it doesn't panic
        let result = show_version(false);
        assert!(result.is_ok());
    }

    #[test]
    fn test_show_version_verbose() {
        // Just ensure it doesn't panic
        let result = show_version(true);
        assert!(result.is_ok());
    }
}
