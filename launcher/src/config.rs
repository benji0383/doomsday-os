//! Configuration and path utilities for the Doomsday launcher.

use std::path::PathBuf;

use crate::error::{LauncherError, LauncherResult};

/// Get the cache directory for extracted archives.
///
/// Uses `~/.cache/doomsday/{version}/` on Linux/Mac.
pub fn get_cache_dir(version: &str) -> LauncherResult<PathBuf> {
    let cache_base = dirs::cache_dir().ok_or_else(|| {
        LauncherError::CacheCreationFailed("Could not determine cache directory".to_string())
    })?;

    let cache_dir = cache_base.join("doomsday").join(version);
    Ok(cache_dir)
}

/// Get the Doomsday root directory.
///
/// This is the directory containing the extracted archive contents:
/// - `python/` - Python interpreter
/// - `bin/` - Binary tools (ollama, kiwix-serve, etc.)
/// - `app/` - Python application code
/// - `webui/` - Web UI static files
/// - `agents/` - Built-in agent configurations
#[allow(dead_code)]
pub fn get_doomsday_root() -> LauncherResult<PathBuf> {
    // Check if DOOMSDAY_ROOT is already set (we're running from extracted fat binary)
    if let Ok(root) = std::env::var("DOOMSDAY_ROOT") {
        return Ok(PathBuf::from(root));
    }

    // Otherwise, try to determine from the current executable location
    let exe_path = std::env::current_exe()?;
    let exe_dir = exe_path.parent().ok_or_else(|| {
        LauncherError::Config("Could not determine executable directory".to_string())
    })?;

    // Check if we're in a development environment (running from source)
    // In this case, binaries might be in the path or we need to use system versions
    Ok(exe_dir.to_path_buf())
}

/// Validate that a data directory has the required structure.
///
/// A valid data directory must contain:
/// - `models/` directory (may contain *.gguf files)
/// - `zim/` directory (may contain *.zim files)
pub fn validate_data_dir(data_dir: &PathBuf) -> LauncherResult<()> {
    if !data_dir.exists() {
        return Err(LauncherError::DataDirNotFound(data_dir.clone()));
    }

    if !data_dir.is_dir() {
        return Err(LauncherError::DataDirNotFound(data_dir.clone()));
    }

    let models_dir = data_dir.join("models");
    if !models_dir.exists() {
        return Err(LauncherError::DataDirInvalid {
            path: data_dir.clone(),
            required: "models".to_string(),
        });
    }

    let zim_dir = data_dir.join("zim");
    if !zim_dir.exists() {
        return Err(LauncherError::DataDirInvalid {
            path: data_dir.clone(),
            required: "zim".to_string(),
        });
    }

    Ok(())
}

/// Environment variables set by the launcher before executing components.
pub struct LauncherEnv {
    /// Path to the extracted Doomsday root directory.
    pub doomsday_root: PathBuf,
    /// Path to the user-provided data directory.
    pub doomsday_data: PathBuf,
    /// Path to the Python home directory.
    pub python_home: PathBuf,
    /// Path to the Python application code (contains the doomsday module).
    pub python_path: PathBuf,
    /// Path to Ollama libraries (lib/ollama/).
    pub ollama_lib_path: PathBuf,
}

impl LauncherEnv {
    /// Create a new launcher environment from the given paths.
    pub fn new(doomsday_root: PathBuf, doomsday_data: PathBuf) -> Self {
        let python_home = doomsday_root.join("python");
        let python_path = doomsday_root.join("app");
        let ollama_lib_path = doomsday_root.join("lib").join("ollama");
        Self {
            doomsday_root,
            doomsday_data,
            python_home,
            python_path,
            ollama_lib_path,
        }
    }

    /// Set all launcher environment variables.
    pub fn apply(&self) {
        std::env::set_var("DOOMSDAY_ROOT", &self.doomsday_root);
        std::env::set_var("DOOMSDAY_DATA", &self.doomsday_data);
        std::env::set_var("PYTHONHOME", &self.python_home);

        // Set PYTHONPATH so Python can find the doomsday module in app/
        std::env::set_var("PYTHONPATH", &self.python_path);

        // Also update PATH to include our binaries
        let bin_dir = self.doomsday_root.join("bin");
        let python_bin = self.python_home.join("bin");

        let current_path = std::env::var("PATH").unwrap_or_default();
        let new_path = format!(
            "{}:{}:{}",
            bin_dir.display(),
            python_bin.display(),
            current_path
        );
        std::env::set_var("PATH", new_path);

        // Set LD_LIBRARY_PATH for Ollama libraries (CPU optimizations and CUDA/Vulkan)
        // Ollama looks for libraries relative to its binary, but also respects LD_LIBRARY_PATH
        if self.ollama_lib_path.exists() {
            let current_ld_path = std::env::var("LD_LIBRARY_PATH").unwrap_or_default();
            let new_ld_path = if current_ld_path.is_empty() {
                format!("{}", self.ollama_lib_path.display())
            } else {
                format!("{}:{}", self.ollama_lib_path.display(), current_ld_path)
            };
            std::env::set_var("LD_LIBRARY_PATH", new_ld_path);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use tempfile::TempDir;

    #[test]
    fn test_get_cache_dir() {
        let cache_dir = get_cache_dir("1.0.0").unwrap();
        assert!(cache_dir.ends_with("doomsday/1.0.0"));
    }

    #[test]
    fn test_validate_data_dir_not_found() {
        let result = validate_data_dir(&PathBuf::from("/nonexistent/path"));
        assert!(matches!(result, Err(LauncherError::DataDirNotFound(_))));
    }

    #[test]
    fn test_validate_data_dir_missing_models() {
        let temp = TempDir::new().unwrap();
        std::fs::create_dir(temp.path().join("zim")).unwrap();

        let result = validate_data_dir(&temp.path().to_path_buf());
        assert!(matches!(
            result,
            Err(LauncherError::DataDirInvalid { required, .. }) if required == "models"
        ));
    }

    #[test]
    fn test_validate_data_dir_missing_zim() {
        let temp = TempDir::new().unwrap();
        std::fs::create_dir(temp.path().join("models")).unwrap();

        let result = validate_data_dir(&temp.path().to_path_buf());
        assert!(matches!(
            result,
            Err(LauncherError::DataDirInvalid { required, .. }) if required == "zim"
        ));
    }

    #[test]
    fn test_validate_data_dir_valid() {
        let temp = TempDir::new().unwrap();
        std::fs::create_dir(temp.path().join("models")).unwrap();
        std::fs::create_dir(temp.path().join("zim")).unwrap();

        let result = validate_data_dir(&temp.path().to_path_buf());
        assert!(result.is_ok());
    }

    #[test]
    fn test_launcher_env_new() {
        let root = PathBuf::from("/opt/doomsday");
        let data = PathBuf::from("/data");

        let env = LauncherEnv::new(root.clone(), data.clone());

        assert_eq!(env.doomsday_root, root);
        assert_eq!(env.doomsday_data, data);
        assert_eq!(env.python_home, PathBuf::from("/opt/doomsday/python"));
        assert_eq!(env.python_path, PathBuf::from("/opt/doomsday/app"));
        assert_eq!(
            env.ollama_lib_path,
            PathBuf::from("/opt/doomsday/lib/ollama")
        );
    }
}
