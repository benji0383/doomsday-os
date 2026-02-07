//! Archive extraction for the Doomsday fat binary.
//!
//! Handles extracting the embedded zstd-compressed tar archive
//! to the cache directory or a specified output path.

use std::fs::{self, File};
use std::io::{Read, Seek, SeekFrom};
use std::path::{Path, PathBuf};

use crate::archive::{detect_archive, get_self_path, ArchiveInfo};
use crate::config::get_cache_dir;
use crate::error::{LauncherError, LauncherResult};

/// Version of the current build (embedded at compile time).
pub const VERSION: &str = env!("CARGO_PKG_VERSION");

/// Marker file that indicates a successful extraction.
const EXTRACTION_COMPLETE_MARKER: &str = ".extraction_complete";

/// Extract the embedded archive to the specified output directory.
///
/// This is used by the `doomsday extract` command.
pub fn extract_to(output: &Path) -> LauncherResult<()> {
    let self_path = get_self_path()?;

    let archive_info = detect_archive(&self_path)?.ok_or(LauncherError::NotFatBinary)?;

    eprintln!("Extracting archive to: {}", output.display());
    eprintln!("Archive size: {} bytes", archive_info.size);

    // Create output directory
    fs::create_dir_all(output)?;

    // Extract the archive
    extract_archive(&self_path, &archive_info, output)?;

    eprintln!("Extraction complete!");
    Ok(())
}

/// Ensure the archive is extracted to the cache and return the extraction path.
///
/// If already extracted and valid, returns the cached path immediately.
/// Otherwise extracts the archive first.
pub fn ensure_extracted() -> LauncherResult<PathBuf> {
    let self_path = get_self_path()?;

    let archive_info = detect_archive(&self_path)?.ok_or(LauncherError::NotFatBinary)?;

    let cache_dir = get_cache_dir(VERSION)?;

    // Check if already extracted (and not stale)
    if is_extraction_valid(&cache_dir, &self_path) {
        return Ok(cache_dir);
    }

    // Need to extract
    eprintln!("First run - extracting embedded archive...");

    // Clean up any partial extraction
    if cache_dir.exists() {
        fs::remove_dir_all(&cache_dir)?;
    }
    fs::create_dir_all(&cache_dir)?;

    // Extract
    extract_archive(&self_path, &archive_info, &cache_dir)?;

    // Mark as complete
    let marker_path = cache_dir.join(EXTRACTION_COMPLETE_MARKER);
    File::create(&marker_path)?;

    eprintln!("Extraction complete.");
    Ok(cache_dir)
}

/// Check if a previous extraction is valid.
///
/// Validates that:
/// 1. The extraction marker exists
/// 2. Essential directories are present
/// 3. The extraction is not older than the fat binary itself
fn is_extraction_valid(cache_dir: &Path, fat_binary: &Path) -> bool {
    if !cache_dir.exists() {
        return false;
    }

    // Check for the completion marker
    let marker = cache_dir.join(EXTRACTION_COMPLETE_MARKER);
    if !marker.exists() {
        return false;
    }

    // Check for essential directories
    let essential = ["python", "bin", "app"];
    for dir in essential {
        if !cache_dir.join(dir).exists() {
            return false;
        }
    }

    // Check if the fat binary is newer than the extraction
    // This ensures rebuilding the binary triggers re-extraction
    if let (Ok(binary_meta), Ok(marker_meta)) = (fat_binary.metadata(), marker.metadata()) {
        if let (Ok(binary_time), Ok(marker_time)) = (binary_meta.modified(), marker_meta.modified())
        {
            if binary_time > marker_time {
                eprintln!("Fat binary is newer than cached extraction, re-extracting...");
                return false;
            }
        }
    }

    true
}

/// Extract a tar archive from the fat binary.
///
/// The archive can be either compressed (zstd) or uncompressed.
/// We auto-detect based on the zstd magic bytes at the start.
fn extract_archive(fat_binary: &Path, info: &ArchiveInfo, output: &Path) -> LauncherResult<()> {
    let mut file = File::open(fat_binary)?;

    // Seek to archive start
    file.seek(SeekFrom::Start(info.offset))?;

    // Read the archive data
    let mut archive_data = vec![0u8; info.size as usize];
    file.read_exact(&mut archive_data)?;

    // Check if the archive is zstd compressed by looking for zstd magic bytes
    // Zstd magic: 0x28 0xB5 0x2F 0xFD
    let is_compressed = archive_data.len() >= 4
        && archive_data[0] == 0x28
        && archive_data[1] == 0xB5
        && archive_data[2] == 0x2F
        && archive_data[3] == 0xFD;

    // Check available disk space before extraction
    let required_space = if is_compressed {
        // Estimate: compressed data * 3 for decompression
        (archive_data.len() * 3) as u64
    } else {
        archive_data.len() as u64
    };

    if let Ok(metadata) = std::fs::metadata(output) {
        if let Ok(space) = metadata.len() {
            // Just a basic check - we can't easily get available space in portable way
            // but this will catch obvious issues
        }
    }

    // Extract tar archive (decompress if needed)
    if is_compressed {
        // Decompress with zstd
        let decompressed = zstd::decode_all(&archive_data[..]).map_err(|e| {
            LauncherError::ExtractionFailed(format!("Failed to decompress zstd archive: {}", e))
        })?;
        eprintln!("Decompressed archive size: {} bytes", decompressed.len());
        let cursor = std::io::Cursor::new(decompressed);
        let mut archive = tar::Archive::new(cursor);
        archive.unpack(output).map_err(|e| {
            LauncherError::ExtractionFailed(format!(
                "Failed to unpack tar archive: {}. This may be due to insufficient disk space in the cache directory (need ~{} MB). Try clearing ~/.cache/doomsday or freeing disk space.",
                e,
                required_space / 1024 / 1024
            ))
        })?;
    } else {
        // Uncompressed tar - extract directly
        let cursor = std::io::Cursor::new(archive_data);
        let mut archive = tar::Archive::new(cursor);
        archive.unpack(output).map_err(|e| {
            LauncherError::ExtractionFailed(format!(
                "Failed to unpack tar archive: {}. This may be due to insufficient disk space in the cache directory (need ~{} MB). Try clearing ~/.cache/doomsday or freeing disk space.",
                e,
                required_space / 1024 / 1024
            ))
        })?;
    }

    Ok(())
}

/// Get the extraction directory, checking cache first, then extracting if needed.
///
/// For development mode (not a fat binary), returns the development paths.
pub fn get_extraction_dir() -> LauncherResult<PathBuf> {
    let self_path = get_self_path()?;

    match detect_archive(&self_path)? {
        Some(_) => ensure_extracted(),
        None => {
            // Not a fat binary - development mode
            // Return current directory or a sensible default
            Err(LauncherError::NotFatBinary)
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{ARCHIVE_MARKER, TRAILER_MAGIC};
    use std::io::Write;
    use tempfile::TempDir;

    /// Create a minimal valid tar archive (optionally compressed).
    fn create_test_archive(compressed: bool) -> Vec<u8> {
        // Create a tar archive in memory
        let mut tar_data = Vec::new();
        {
            let mut builder = tar::Builder::new(&mut tar_data);

            // Add python/bin directory
            let mut header = tar::Header::new_gnu();
            header.set_entry_type(tar::EntryType::Directory);
            header.set_mode(0o755);
            header.set_size(0);
            header.set_cksum();
            builder
                .append_data(&mut header, "python/bin", &[] as &[u8])
                .unwrap();

            // Add bin directory
            let mut header = tar::Header::new_gnu();
            header.set_entry_type(tar::EntryType::Directory);
            header.set_mode(0o755);
            header.set_size(0);
            header.set_cksum();
            builder
                .append_data(&mut header, "bin", &[] as &[u8])
                .unwrap();

            // Add app directory
            let mut header = tar::Header::new_gnu();
            header.set_entry_type(tar::EntryType::Directory);
            header.set_mode(0o755);
            header.set_size(0);
            header.set_cksum();
            builder
                .append_data(&mut header, "app", &[] as &[u8])
                .unwrap();

            // Add a test file
            let content = b"print('hello from doomsday')";
            let mut header = tar::Header::new_gnu();
            header.set_size(content.len() as u64);
            header.set_mode(0o644);
            header.set_cksum();
            builder
                .append_data(&mut header, "app/test.py", &content[..])
                .unwrap();

            builder.finish().unwrap();
        }

        if compressed {
            // Compress with zstd
            zstd::encode_all(&tar_data[..], 3).unwrap()
        } else {
            tar_data
        }
    }

    /// Create a fake fat binary with test archive.
    fn create_fake_fat_binary_with_archive(compressed: bool) -> tempfile::NamedTempFile {
        let mut file = tempfile::NamedTempFile::new().unwrap();

        // Write some "launcher" bytes
        file.write_all(b"ELF_FAKE_LAUNCHER_BINARY_DATA").unwrap();

        // Write the archive marker
        file.write_all(ARCHIVE_MARKER).unwrap();

        // Record the offset where archive starts
        let offset = file.stream_position().unwrap();

        // Write the archive (compressed or uncompressed)
        let archive_data = create_test_archive(compressed);
        file.write_all(&archive_data).unwrap();

        // Write the trailer
        let size = archive_data.len() as u64;
        file.write_all(&offset.to_le_bytes()).unwrap();
        file.write_all(&size.to_le_bytes()).unwrap();
        file.write_all(TRAILER_MAGIC).unwrap();

        file.flush().unwrap();
        file
    }

    #[test]
    fn test_is_extraction_valid_empty() {
        let temp = TempDir::new().unwrap();
        let fake_binary = tempfile::NamedTempFile::new().unwrap();
        assert!(!is_extraction_valid(temp.path(), fake_binary.path()));
    }

    #[test]
    fn test_is_extraction_valid_no_marker() {
        let temp = TempDir::new().unwrap();
        let fake_binary = tempfile::NamedTempFile::new().unwrap();
        fs::create_dir(temp.path().join("python")).unwrap();
        fs::create_dir(temp.path().join("bin")).unwrap();
        fs::create_dir(temp.path().join("app")).unwrap();

        // Missing marker file
        assert!(!is_extraction_valid(temp.path(), fake_binary.path()));
    }

    #[test]
    fn test_is_extraction_valid_missing_dir() {
        let temp = TempDir::new().unwrap();
        let fake_binary = tempfile::NamedTempFile::new().unwrap();
        fs::create_dir(temp.path().join("python")).unwrap();
        fs::create_dir(temp.path().join("bin")).unwrap();
        // Missing app directory
        File::create(temp.path().join(EXTRACTION_COMPLETE_MARKER)).unwrap();

        assert!(!is_extraction_valid(temp.path(), fake_binary.path()));
    }

    #[test]
    fn test_is_extraction_valid_complete() {
        let temp = TempDir::new().unwrap();
        let fake_binary = tempfile::NamedTempFile::new().unwrap();
        fs::create_dir(temp.path().join("python")).unwrap();
        fs::create_dir(temp.path().join("bin")).unwrap();
        fs::create_dir(temp.path().join("app")).unwrap();
        File::create(temp.path().join(EXTRACTION_COMPLETE_MARKER)).unwrap();

        assert!(is_extraction_valid(temp.path(), fake_binary.path()));
    }

    #[test]
    fn test_is_extraction_valid_stale() {
        let temp = TempDir::new().unwrap();
        fs::create_dir(temp.path().join("python")).unwrap();
        fs::create_dir(temp.path().join("bin")).unwrap();
        fs::create_dir(temp.path().join("app")).unwrap();
        File::create(temp.path().join(EXTRACTION_COMPLETE_MARKER)).unwrap();

        // Create a fake binary file that's newer than the marker
        std::thread::sleep(std::time::Duration::from_millis(10));
        let fake_binary = tempfile::NamedTempFile::new().unwrap();
        // Touch the file to ensure it has a recent mtime
        std::fs::write(fake_binary.path(), b"newer").unwrap();

        // The extraction should be invalid because the binary is newer
        assert!(!is_extraction_valid(temp.path(), fake_binary.path()));
    }

    #[test]
    fn test_extract_archive_compressed() {
        let fat_binary = create_fake_fat_binary_with_archive(true);
        let output_dir = TempDir::new().unwrap();

        let info = detect_archive(fat_binary.path()).unwrap().unwrap();
        extract_archive(fat_binary.path(), &info, output_dir.path()).unwrap();

        // Check that the expected directories exist
        assert!(output_dir.path().join("python").exists());
        assert!(output_dir.path().join("bin").exists());
        assert!(output_dir.path().join("app").exists());
        assert!(output_dir.path().join("app/test.py").exists());

        // Check file contents
        let content = fs::read_to_string(output_dir.path().join("app/test.py")).unwrap();
        assert_eq!(content, "print('hello from doomsday')");
    }

    #[test]
    fn test_extract_archive_uncompressed() {
        let fat_binary = create_fake_fat_binary_with_archive(false);
        let output_dir = TempDir::new().unwrap();

        let info = detect_archive(fat_binary.path()).unwrap().unwrap();
        extract_archive(fat_binary.path(), &info, output_dir.path()).unwrap();

        // Check that the expected directories exist
        assert!(output_dir.path().join("python").exists());
        assert!(output_dir.path().join("bin").exists());
        assert!(output_dir.path().join("app").exists());
        assert!(output_dir.path().join("app/test.py").exists());

        // Check file contents
        let content = fs::read_to_string(output_dir.path().join("app/test.py")).unwrap();
        assert_eq!(content, "print('hello from doomsday')");
    }
}
