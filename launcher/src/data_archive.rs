//! Data archive handling for the Doomsday launcher.
//!
//! Handles extracting data packs (.tar.zst files) to the cache directory
//! and managing the extracted data folder.

use std::fs::{self, File};
use std::path::{Path, PathBuf};

use crate::config::get_cache_dir;
use crate::error::{LauncherError, LauncherResult};
use crate::extract::VERSION;

/// Marker file that indicates a successful data extraction.
const DATA_EXTRACTION_MARKER: &str = ".data_extraction_complete";

/// Get the data cache directory for extracted data archives.
pub fn get_data_cache_dir() -> LauncherResult<PathBuf> {
    let cache_dir = get_cache_dir(VERSION)?;
    let data_cache = cache_dir.join("data");
    Ok(data_cache)
}

/// Check if a path is an archive file (tar.zst or similar).
pub fn is_archive_file(path: &Path) -> bool {
    if !path.is_file() {
        return false;
    }

    let path_str = path.to_string_lossy().to_lowercase();
    path_str.ends_with(".tar.zst")
        || path_str.ends_with(".tzst")
        || path_str.ends_with(".tar.gz")
        || path_str.ends_with(".tgz")
        || path_str.ends_with(".tar.xz")
        || path_str.ends_with(".txz")
        || path_str.ends_with(".tar.bz2")
        || path_str.ends_with(".tbz2")
        || path_str.ends_with(".tar")
        || path_str.ends_with(".zip")
}

/// Check if extracted data exists in the cache and is valid.
pub fn has_cached_data() -> LauncherResult<bool> {
    let data_cache = get_data_cache_dir()?;

    if !data_cache.exists() {
        return Ok(false);
    }

    // Check for the completion marker
    let marker = data_cache.join(DATA_EXTRACTION_MARKER);
    if !marker.exists() {
        return Ok(false);
    }

    // Check for required subdirectories (models/ and zim/)
    let models_dir = data_cache.join("models");
    let zim_dir = data_cache.join("zim");

    if !models_dir.exists() || !zim_dir.exists() {
        return Ok(false);
    }

    Ok(true)
}

/// Get the path to the cached data directory.
///
/// Returns the data cache directory if it exists and is valid.
pub fn get_cached_data_path() -> LauncherResult<Option<PathBuf>> {
    if has_cached_data()? {
        Ok(Some(get_data_cache_dir()?))
    } else {
        Ok(None)
    }
}

/// Extract a data archive to the cache directory.
///
/// Supports .tar.zst, .tar.gz, .tar.xz, .tar.bz2, and .tar formats.
pub fn extract_data_archive(archive_path: &Path) -> LauncherResult<PathBuf> {
    let data_cache = get_data_cache_dir()?;

    eprintln!("Extracting data archive to: {}", data_cache.display());

    // Clean up any previous extraction
    if data_cache.exists() {
        fs::remove_dir_all(&data_cache)?;
    }
    fs::create_dir_all(&data_cache)?;

    // Extract based on file extension
    let path_str = archive_path.to_string_lossy().to_lowercase();

    if path_str.ends_with(".tar.zst") || path_str.ends_with(".tzst") {
        extract_tar_zst(archive_path, &data_cache)?;
    } else if path_str.ends_with(".tar.gz") || path_str.ends_with(".tgz") {
        extract_tar_gz(archive_path, &data_cache)?;
    } else if path_str.ends_with(".tar.xz") || path_str.ends_with(".txz") {
        extract_tar_xz(archive_path, &data_cache)?;
    } else if path_str.ends_with(".tar.bz2") || path_str.ends_with(".tbz2") {
        extract_tar_bz2(archive_path, &data_cache)?;
    } else if path_str.ends_with(".tar") {
        extract_tar(archive_path, &data_cache)?;
    } else {
        return Err(LauncherError::InvalidDataArchive(format!(
            "Unsupported archive format: {}",
            archive_path.display()
        )));
    }

    // Mark as complete
    let marker_path = data_cache.join(DATA_EXTRACTION_MARKER);
    File::create(&marker_path)?;

    eprintln!("Data extraction complete.");
    Ok(data_cache)
}

/// Extract a zstd-compressed tar archive.
fn extract_tar_zst(archive_path: &Path, output_dir: &Path) -> LauncherResult<()> {
    let file = File::open(archive_path)?;
    let decompressed = zstd::decode_all(file)?;
    extract_tar_from_bytes(&decompressed, output_dir)
}

/// Extract a gzip-compressed tar archive.
fn extract_tar_gz(archive_path: &Path, output_dir: &Path) -> LauncherResult<()> {
    use flate2::read::GzDecoder;

    let file = File::open(archive_path)?;
    let mut archive = tar::Archive::new(GzDecoder::new(file));

    archive.unpack(output_dir).map_err(|e| {
        LauncherError::DataArchiveExtractionFailed(format!(
            "Failed to unpack tar.gz archive: {}",
            e
        ))
    })?;

    Ok(())
}

/// Extract an xz-compressed tar archive.
fn extract_tar_xz(archive_path: &Path, output_dir: &Path) -> LauncherResult<()> {
    use xz2::read::XzDecoder;

    let file = File::open(archive_path)?;
    let mut archive = tar::Archive::new(XzDecoder::new(file));

    archive.unpack(output_dir).map_err(|e| {
        LauncherError::DataArchiveExtractionFailed(format!(
            "Failed to unpack tar.xz archive: {}",
            e
        ))
    })?;

    Ok(())
}

/// Extract a bzip2-compressed tar archive.
fn extract_tar_bz2(archive_path: &Path, output_dir: &Path) -> LauncherResult<()> {
    use bzip2::read::BzDecoder;

    let file = File::open(archive_path)?;
    let mut archive = tar::Archive::new(BzDecoder::new(file));

    archive.unpack(output_dir).map_err(|e| {
        LauncherError::DataArchiveExtractionFailed(format!(
            "Failed to unpack tar.bz2 archive: {}",
            e
        ))
    })?;

    Ok(())
}

/// Extract an uncompressed tar archive.
fn extract_tar(archive_path: &Path, output_dir: &Path) -> LauncherResult<()> {
    let file = File::open(archive_path)?;
    let mut archive = tar::Archive::new(file);

    archive.unpack(output_dir).map_err(|e| {
        LauncherError::DataArchiveExtractionFailed(format!("Failed to unpack tar archive: {}", e))
    })?;

    Ok(())
}

/// Extract a tar archive from bytes.
fn extract_tar_from_bytes(data: &[u8], output_dir: &Path) -> LauncherResult<()> {
    let cursor = std::io::Cursor::new(data);
    let mut archive = tar::Archive::new(cursor);

    archive.unpack(output_dir).map_err(|e| {
        LauncherError::DataArchiveExtractionFailed(format!("Failed to unpack tar archive: {}", e))
    })?;

    Ok(())
}

/// Default data archive filenames to search for in the current directory.
const DEFAULT_DATA_FILES: &[&str] = &["doomsday-data.tar.zst", "doomsday-data.tar"];

/// Find a default data archive in the current directory.
///
/// Searches for `doomsday-data.tar.zst` or `doomsday-data.tar` in the current
/// working directory.
pub fn find_default_data_archive() -> LauncherResult<Option<PathBuf>> {
    let current_dir = std::env::current_dir()?;

    for filename in DEFAULT_DATA_FILES {
        let path = current_dir.join(filename);
        if path.exists() && path.is_file() {
            return Ok(Some(path));
        }
    }

    Ok(None)
}

/// Resolve the data path, handling both directories and archives.
///
/// This function implements the logic:
/// 1. If cached data exists, use it (ignore --data argument)
/// 2. If --data is provided and is an archive, extract it to cache and use the cache
/// 3. If --data is provided and is a directory, use it directly
/// 4. If no --data, search for default data archives in current directory
/// 5. Otherwise, return an error
pub fn resolve_data_path(data_arg: Option<&PathBuf>) -> LauncherResult<PathBuf> {
    // First, check if we have cached data from a previous extraction
    if let Some(cached_path) = get_cached_data_path()? {
        eprintln!("Using cached data from: {}", cached_path.display());
        return Ok(cached_path);
    }

    // Determine the data path to use
    let data_path = if let Some(path) = data_arg {
        // User provided --data argument
        path.clone()
    } else if let Some(default_path) = find_default_data_archive()? {
        // Found a default data archive in current directory
        eprintln!("Found default data archive: {}", default_path.display());
        default_path
    } else {
        // No data source available
        return Err(LauncherError::Config(
            "--data is required (or cached data must exist from a previous run, \
             or a default data archive like doomsday-data.tar.zst must be in the current directory)"
                .to_string(),
        ));
    };

    // Check if the data path is an archive
    if is_archive_file(&data_path) {
        // Extract the archive and return the cache path
        extract_data_archive(&data_path)
    } else {
        // Assume it's a directory, return as-is
        // Validation will happen later
        Ok(data_path)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::io::Write;
    use tempfile::TempDir;

    #[test]
    fn test_is_archive_file_tar_zst() {
        let temp = TempDir::new().unwrap();
        let path = temp.path().join("data.tar.zst");
        File::create(&path).unwrap();
        assert!(is_archive_file(&path));
    }

    #[test]
    fn test_is_archive_file_tgz() {
        let temp = TempDir::new().unwrap();
        let path = temp.path().join("data.tgz");
        File::create(&path).unwrap();
        assert!(is_archive_file(&path));
    }

    #[test]
    fn test_is_archive_file_directory() {
        let temp = TempDir::new().unwrap();
        assert!(!is_archive_file(temp.path()));
    }

    #[test]
    fn test_is_archive_file_regular_file() {
        let temp = TempDir::new().unwrap();
        let file_path = temp.path().join("data.txt");
        File::create(&file_path).unwrap();
        assert!(!is_archive_file(&file_path));
    }

    #[test]
    fn test_has_cached_data_empty() {
        // This will use the actual cache dir, but it shouldn't exist yet
        let result = has_cached_data();
        assert!(result.is_ok());
        // Should be false since we haven't extracted anything
        assert!(!result.unwrap());
    }

    fn create_test_data_archive() -> Vec<u8> {
        // Create a tar archive in memory with models/ and zim/ directories
        let mut tar_data = Vec::new();
        {
            let mut builder = tar::Builder::new(&mut tar_data);

            // Add models directory
            let mut header = tar::Header::new_gnu();
            header.set_entry_type(tar::EntryType::Directory);
            header.set_mode(0o755);
            header.set_size(0);
            header.set_cksum();
            builder
                .append_data(&mut header, "models", &[] as &[u8])
                .unwrap();

            // Add zim directory
            let mut header = tar::Header::new_gnu();
            header.set_entry_type(tar::EntryType::Directory);
            header.set_mode(0o755);
            header.set_size(0);
            header.set_cksum();
            builder
                .append_data(&mut header, "zim", &[] as &[u8])
                .unwrap();

            // Add a dummy model file
            let content = b"dummy model data";
            let mut header = tar::Header::new_gnu();
            header.set_size(content.len() as u64);
            header.set_mode(0o644);
            header.set_cksum();
            builder
                .append_data(&mut header, "models/test.gguf", &content[..])
                .unwrap();

            // Add a dummy zim file
            let content = b"dummy zim data";
            let mut header = tar::Header::new_gnu();
            header.set_size(content.len() as u64);
            header.set_mode(0o644);
            header.set_cksum();
            builder
                .append_data(&mut header, "zim/test.zim", &content[..])
                .unwrap();

            builder.finish().unwrap();
        }

        // Compress with zstd
        zstd::encode_all(&tar_data[..], 3).unwrap()
    }

    #[test]
    fn test_extract_data_archive() {
        let temp = TempDir::new().unwrap();
        let archive_path = temp.path().join("data.tar.zst");

        // Create the archive
        let archive_data = create_test_data_archive();
        let mut file = File::create(&archive_path).unwrap();
        file.write_all(&archive_data).unwrap();
        drop(file);

        // Extract it
        let result = extract_data_archive(&archive_path);
        assert!(result.is_ok());

        let extracted_path = result.unwrap();

        // Verify the extraction
        assert!(extracted_path.join("models").exists());
        assert!(extracted_path.join("zim").exists());
        assert!(extracted_path.join("models/test.gguf").exists());
        assert!(extracted_path.join("zim/test.zim").exists());
        assert!(extracted_path.join(DATA_EXTRACTION_MARKER).exists());

        // Clean up
        let _ = fs::remove_dir_all(&extracted_path);
    }

    #[test]
    fn test_resolve_data_path_with_directory() {
        let temp = TempDir::new().unwrap();

        // Create models and zim directories
        fs::create_dir(temp.path().join("models")).unwrap();
        fs::create_dir(temp.path().join("zim")).unwrap();

        let data_path = temp.path().to_path_buf();
        let result = resolve_data_path(Some(&data_path));

        assert!(result.is_ok());
        assert_eq!(result.unwrap(), data_path);
    }

    #[test]
    fn test_resolve_data_path_no_argument_no_cache() {
        // Ensure no cached data exists by using a fresh temp approach
        let result = resolve_data_path(None);
        assert!(result.is_err());
    }
}
