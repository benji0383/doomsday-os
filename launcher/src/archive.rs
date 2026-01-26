//! Archive detection and reading for the Doomsday fat binary.
//!
//! The fat binary format:
//! ```text
//! ┌────────────────────────────────────┐
//! │  Launcher ELF binary               │
//! ├────────────────────────────────────┤
//! │  __DOOMSDAY_ARCHIVE__ marker       │
//! ├────────────────────────────────────┤
//! │  Embedded archive (zstd + tar)     │
//! ├────────────────────────────────────┤
//! │  Trailer:                          │
//! │    - Archive offset (8 bytes, LE)  │
//! │    - Archive size (8 bytes, LE)    │
//! │    - Magic: DOOMSDAY_END (12 bytes)│
//! └────────────────────────────────────┘
//! ```

use std::fs::File;
use std::io::{Read, Seek, SeekFrom};
use std::path::Path;

use crate::error::{LauncherError, LauncherResult};
use crate::{ARCHIVE_MARKER, TRAILER_MAGIC, TRAILER_SIZE};

/// Information about the embedded archive.
#[derive(Debug, Clone)]
pub struct ArchiveInfo {
    /// Offset of the archive data within the fat binary.
    pub offset: u64,
    /// Size of the archive data in bytes.
    pub size: u64,
}

/// Reads the trailer from the end of a file and returns archive info if valid.
pub fn read_trailer(file: &mut File) -> LauncherResult<ArchiveInfo> {
    // Seek to the trailer location
    file.seek(SeekFrom::End(-(TRAILER_SIZE as i64)))?;
    
    let mut trailer = [0u8; TRAILER_SIZE];
    file.read_exact(&mut trailer)?;
    
    // Parse trailer components
    let offset = u64::from_le_bytes(trailer[0..8].try_into().unwrap());
    let size = u64::from_le_bytes(trailer[8..16].try_into().unwrap());
    let magic = &trailer[16..28];
    
    // Validate magic
    if magic != TRAILER_MAGIC {
        return Err(LauncherError::NoEmbeddedArchive);
    }
    
    Ok(ArchiveInfo { offset, size })
}

/// Detects if the given file is a fat binary with an embedded archive.
pub fn detect_archive(path: &Path) -> LauncherResult<Option<ArchiveInfo>> {
    let mut file = match File::open(path) {
        Ok(f) => f,
        Err(_) => return Ok(None),
    };
    
    // Check file size is at least large enough for a trailer
    let file_size = file.metadata()?.len();
    if file_size < TRAILER_SIZE as u64 {
        return Ok(None);
    }
    
    match read_trailer(&mut file) {
        Ok(info) => {
            // Validate that the offset and size make sense
            if info.offset + info.size > file_size - TRAILER_SIZE as u64 {
                return Err(LauncherError::CorruptedArchive(
                    "Archive offset/size extends beyond file".to_string(),
                ));
            }
            
            // Optionally verify the marker exists at the expected location
            if info.offset >= ARCHIVE_MARKER.len() as u64 {
                let marker_offset = info.offset - ARCHIVE_MARKER.len() as u64;
                file.seek(SeekFrom::Start(marker_offset))?;
                let mut marker = [0u8; 20]; // ARCHIVE_MARKER length
                file.read_exact(&mut marker)?;
                
                if &marker != ARCHIVE_MARKER {
                    return Err(LauncherError::CorruptedArchive(
                        "Archive marker not found at expected location".to_string(),
                    ));
                }
            }
            
            Ok(Some(info))
        }
        Err(LauncherError::NoEmbeddedArchive) => Ok(None),
        Err(e) => Err(e),
    }
}

/// Returns the path to the current executable.
pub fn get_self_path() -> LauncherResult<std::path::PathBuf> {
    Ok(std::env::current_exe()?)
}

/// Detects if the current executable is a fat binary.
pub fn is_fat_binary() -> bool {
    match get_self_path() {
        Ok(path) => match detect_archive(&path) {
            Ok(Some(_)) => true,
            _ => false,
        },
        Err(_) => false,
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::io::Write;
    use tempfile::NamedTempFile;
    
    fn create_fake_fat_binary(archive_data: &[u8]) -> NamedTempFile {
        let mut file = NamedTempFile::new().unwrap();
        
        // Write some "launcher" bytes
        file.write_all(b"ELF_HEADER_FAKE_DATA").unwrap();
        
        // Write the archive marker
        file.write_all(ARCHIVE_MARKER).unwrap();
        
        // Record the offset where archive starts
        let offset = file.stream_position().unwrap();
        
        // Write the "archive" data
        file.write_all(archive_data).unwrap();
        
        // Write the trailer
        let size = archive_data.len() as u64;
        file.write_all(&offset.to_le_bytes()).unwrap();
        file.write_all(&size.to_le_bytes()).unwrap();
        file.write_all(TRAILER_MAGIC).unwrap();
        
        file.flush().unwrap();
        file
    }
    
    #[test]
    fn test_read_trailer_valid() {
        let fake_archive = b"compressed_archive_data_here";
        let file = create_fake_fat_binary(fake_archive);
        
        let mut f = File::open(file.path()).unwrap();
        let info = read_trailer(&mut f).unwrap();
        
        assert_eq!(info.size, fake_archive.len() as u64);
    }
    
    #[test]
    fn test_read_trailer_invalid_magic() {
        let mut file = NamedTempFile::new().unwrap();
        
        // Write some data with invalid trailer
        file.write_all(b"some random data").unwrap();
        file.write_all(&[0u8; 8]).unwrap();  // offset
        file.write_all(&[0u8; 8]).unwrap();  // size
        file.write_all(b"INVALID_MAGIC").unwrap();  // wrong magic
        file.flush().unwrap();
        
        let mut f = File::open(file.path()).unwrap();
        let result = read_trailer(&mut f);
        
        assert!(matches!(result, Err(LauncherError::NoEmbeddedArchive)));
    }
    
    #[test]
    fn test_detect_archive_valid() {
        let fake_archive = b"compressed_archive_data_here";
        let file = create_fake_fat_binary(fake_archive);
        
        let result = detect_archive(file.path()).unwrap();
        assert!(result.is_some());
        
        let info = result.unwrap();
        assert_eq!(info.size, fake_archive.len() as u64);
    }
    
    #[test]
    fn test_detect_archive_not_fat_binary() {
        let mut file = NamedTempFile::new().unwrap();
        file.write_all(b"This is just a regular file").unwrap();
        file.flush().unwrap();
        
        let result = detect_archive(file.path()).unwrap();
        assert!(result.is_none());
    }
    
    #[test]
    fn test_detect_archive_file_too_small() {
        let mut file = NamedTempFile::new().unwrap();
        file.write_all(b"tiny").unwrap();
        file.flush().unwrap();
        
        let result = detect_archive(file.path()).unwrap();
        assert!(result.is_none());
    }
    
    #[test]
    fn test_detect_archive_nonexistent() {
        let result = detect_archive(Path::new("/nonexistent/path/to/file")).unwrap();
        assert!(result.is_none());
    }
}
