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
use crate::error::{LauncherError, LauncherResult};
use crate::extract::{get_extraction_dir, VERSION};
use crate::Args;

/// Show version information.
pub fn show_version(verbose: bool) -> LauncherResult<()> {
    println!("Doomsday v{}", VERSION);
    
    if verbose {
        println!();
        println!("Build information:");
        println!("  Fat binary: {}", if is_fat_binary() { "yes" } else { "no (development mode)" });
        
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
    let data_path = args.data.clone()
        .ok_or_else(|| LauncherError::Config("--data is required".to_string()))?;
    
    // Validate data directory
    validate_data_dir(&data_path)?;
    
    // Determine if we're running from a fat binary or development mode
    if is_fat_binary() {
        run_full_fat_binary(args, &data_path)
    } else {
        run_full_development(args, &data_path)
    }
}

/// Run full system from fat binary.
fn run_full_fat_binary(args: &Args, data_path: &PathBuf) -> LauncherResult<()> {
    let extraction_dir = get_extraction_dir()?;
    
    // Set up environment
    let env = LauncherEnv::new(extraction_dir.clone(), data_path.clone());
    env.apply();
    
    // Execute the Python supervisor
    let python_bin = extraction_dir.join("python/bin/python3");
    
    let mut cmd = Command::new(&python_bin);
    cmd.arg("-m").arg("doomsday.cli");
    cmd.arg("run");
    cmd.arg(data_path);
    
    if args.web {
        cmd.arg("--web");
    }
    if args.headless {
        cmd.arg("--headless");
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
    if args.headless {
        cmd_str.push_str(" --headless");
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
    if args.headless {
        cmd.arg("--headless");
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

/// Run the API server only.
pub fn run_serve(args: &Args, port: u16) -> LauncherResult<()> {
    let data_path = args.data.clone()
        .ok_or_else(|| LauncherError::Config("--data is required for serve".to_string()))?;
    
    validate_data_dir(&data_path)?;
    
    if is_fat_binary() {
        let extraction_dir = get_extraction_dir()?;
        let env = LauncherEnv::new(extraction_dir.clone(), data_path.clone());
        env.apply();
        
        let python_bin = extraction_dir.join("python/bin/python3");
        
        let mut cmd = Command::new(&python_bin);
        cmd.arg("-m").arg("doomsday.cli");
        cmd.arg("run");
        cmd.arg(&data_path);
        cmd.arg("--headless");
        cmd.arg("--port").arg(port.to_string());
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
        let mut cmd = Command::new("uv");
        cmd.arg("run");
        cmd.arg("doomsday");
        cmd.arg("run");
        cmd.arg(&data_path);
        cmd.arg("--headless");
        cmd.arg("--port").arg(port.to_string());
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

/// Run the TUI client.
pub fn run_tui(_args: &Args, api: &str) -> LauncherResult<()> {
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
        
        let err = cmd.exec();
        Err(LauncherError::ExecutionFailed {
            component: "TUI".to_string(),
            reason: err.to_string(),
        })
    } else {
        // Development mode - try to find TUI in the workspace
        eprintln!("Running TUI in development mode");
        
        let mut cmd = Command::new("cargo");
        cmd.arg("run");
        cmd.arg("--manifest-path").arg("tui/Cargo.toml");
        cmd.arg("--");
        cmd.arg("--api-url").arg(api);
        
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
