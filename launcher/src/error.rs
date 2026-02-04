//! Error types for the Doomsday launcher.

use std::path::PathBuf;
use thiserror::Error;

/// Result type for launcher operations.
pub type LauncherResult<T> = Result<T, LauncherError>;

/// Errors that can occur during launcher operation.
#[derive(Error, Debug)]
pub enum LauncherError {
    /// Data directory not found or invalid.
    #[error("Data directory not found: {0}")]
    DataDirNotFound(PathBuf),

    /// Data directory is missing required subdirectories.
    #[error("Data directory missing required subdirectory '{required}' in: {path}")]
    DataDirInvalid { path: PathBuf, required: String },

    /// No embedded archive found in the binary.
    #[error("No embedded archive found in binary")]
    NoEmbeddedArchive,

    /// Archive extraction failed.
    #[error("Failed to extract archive: {0}")]
    ExtractionFailed(String),

    /// Archive integrity check failed.
    #[error("Archive integrity check failed: expected {expected}, got {actual}")]
    #[allow(dead_code)]
    IntegrityCheckFailed { expected: String, actual: String },

    /// Cache directory could not be created.
    #[error("Failed to create cache directory: {0}")]
    CacheCreationFailed(String),

    /// Component binary not found.
    #[error("Component binary not found: {component}")]
    ComponentNotFound { component: String },

    /// Failed to execute component.
    #[error("Failed to execute {component}: {reason}")]
    ExecutionFailed { component: String, reason: String },

    /// IO error.
    #[error("IO error: {0}")]
    Io(#[from] std::io::Error),

    /// Environment variable error.
    #[error("Environment error: {0}")]
    Env(#[from] std::env::VarError),

    /// Configuration error.
    #[error("Configuration error: {0}")]
    Config(String),

    /// Not running from a fat binary (no archive embedded).
    #[error("Not running from a fat binary - no archive embedded")]
    NotFatBinary,

    /// Archive is corrupted or invalid.
    #[error("Archive is corrupted: {0}")]
    CorruptedArchive(String),

    /// Data archive extraction failed.
    #[error("Failed to extract data archive: {0}")]
    DataArchiveExtractionFailed(String),

    /// Data archive is not a valid archive file.
    #[error("Data archive is not a valid archive: {0}")]
    InvalidDataArchive(String),
}
