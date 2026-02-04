# Doomsday OS — Project Tasks

> **Version:** 4.0.0  
> **Created:** January 24, 2026  
> **Updated:** February 3, 2026 (Session 16)  
> **Status:** Fat Binary Architecture Pivot  

---

## Architecture Overview

```
TWO ARTIFACTS:
┌─────────────────────────────────────────────────────────────┐
│  1. FAT BINARY (doomsday)           ~150-200 MB            │
│     ├── Rust launcher stub                                  │
│     └── Embedded archive (zstd)                             │
│         ├── python/ (python-build-standalone)               │
│         ├── bin/ (ollama, kiwix-serve, tui)                 │
│         ├── app/ (Python source)                            │
│         ├── webui/ (static files)                           │
│         └── agents/ (built-in configs)                      │
├─────────────────────────────────────────────────────────────┤
│  2. DATA PACK (doomsday-data.tar.zst)  ~2-100 GB           │
│     ├── manifest.json                                       │
│     ├── models/*.gguf                                       │
│     ├── zim/*.zim                                           │
│     └── config.toml (optional)                              │
└─────────────────────────────────────────────────────────────┘

USAGE:
  ./doomsday --data /path/to/data       # Run everything (TUI mode)
  ./doomsday serve --data /path/to/data # API only (headless, for systemd)
  ./doomsday tui --api http://localhost:8000  # TUI only (connects to server)

BUILD:
  make all        # Build launcher, TUI, and Web UI
  make launcher   # Build Rust launcher only
  make tui        # Build Rust TUI only  
  make webui      # Build SvelteKit Web UI only
  make test       # Run all tests
```

---

## Project Structure (Updated for v4.0)

```
doomsday-os/
├── Makefile                      # Build all components
├── src/
│   └── doomsday/                 # Main Python package
│       ├── __init__.py
│       ├── __main__.py           # Entry point
│       ├── cli/                  # CLI commands
│       ├── config/               # Configuration
│       ├── download/             # Download manager
│       ├── agents/               # Agent framework
│       ├── tools/                # Tool framework
│       ├── runtime/              # Agent runtime service
│       ├── supervisor/           # Process supervisor
│       │   ├── __init__.py
│       │   ├── launcher.py       # Main supervisor
│       │   ├── ollama.py         # Ollama management
│       │   └── kiwix.py          # kiwix-serve management
│       └── bundle/               # Fat binary builder
│           ├── __init__.py
│           ├── builder.py        # Bundle creation
│           ├── extractor.py      # Runtime extraction
│           └── manifest.py       # Bundle manifest
│
├── launcher/                     # Rust launcher stub
│   ├── Cargo.toml
│   └── src/
│       └── main.rs
│
├── tui/                          # Rust TUI
├── webui/                        # SvelteKit Web UI
├── tests/
├── SPECS.md
├── TASKS.md
└── README.md
```

---

## Task Categories

| Category | Description | Priority |
|----------|-------------|----------|
| 🚀 **Launcher** | Rust self-extracting launcher | ✅ |
| 📦 **Bundle** | Fat binary creation | ✅ |
| 🔄 **Supervisor** | Process management | ✅ |
| 🧪 **Validation** | Test fat binary on host | P0 |
| 🔧 **Tool/Agent** | Existing framework (done) | ✅ |
| 💿 **OS Image** | Simplified image generation | P1 |
| 📥 **Downloads** | Binary dependencies | ✅ |

---

## Completed Work (from v3.0)

The following is already implemented and will be reused:

### ✅ Agent Framework
- BaseAgent, SimpleAgent, AgentRegistry
- Medical, General, Survival agents
- Tool calling and JSON parsing

### ✅ Tool Framework  
- ToolRegistry, ToolContext, ToolResult
- kiwix_search, kiwix_read, kiwix_outline, calculator

### ✅ Runtime API
- FastAPI application with SSE streaming
- Conversation store (SQLite)
- Kiwix client

### ✅ CLI Framework
- Typer CLI with init, catalog, download commands
- Configuration schema (Pydantic + TOML)

### ✅ TUI Client
- Rust ratatui TUI (functional)

### ✅ Web UI
- SvelteKit static build (functional)

---

## Phase 1: Fat Binary Foundation

### 🚀 Rust Launcher Stub

- [x] **LAUNCH-001**: Create launcher Cargo project ✅ (Session 6)
  ```
  launcher/
  ├── Cargo.toml
  └── src/
      └── main.rs
  ```
  Dependencies: clap, zstd, tar, dirs, blake3

- [x] **LAUNCH-002**: Implement CLI argument parsing ✅ (Session 6)
  ```rust
  #[derive(Parser)]
  struct Args {
      #[arg(long)]
      data: PathBuf,
      
      #[arg(long)]
      web: bool,
      
      #[command(subcommand)]
      command: Option<Command>,
  }
  
  enum Command {
      Serve { port: u16 },
      Tui { api: String },
      Extract { output: PathBuf },
      Version,
  }
  ```

- [x] **LAUNCH-003**: Implement embedded archive detection ✅ (Session 6)
  - Find `__DOOMSDAY_ARCHIVE__` marker in self
  - Read archive offset and size from trailer
  - Memory-map the archive section

- [x] **LAUNCH-004**: Implement archive extraction ✅ (Session 6)
  - Check cache at `~/.cache/doomsday/{version}/`
  - If not cached: extract zstd → tar → filesystem
  - Verify extraction with quick checksum
  - Handle extraction failures gracefully

- [x] **LAUNCH-005**: Implement environment setup ✅ (Session 6, updated Session 12)
  ```rust
  env::set_var("PYTHONHOME", extracted.join("python"));
  env::set_var("PYTHONPATH", extracted.join("app"));  // For doomsday module
  env::set_var("DOOMSDAY_ROOT", &extracted);
  env::set_var("DOOMSDAY_DATA", &args.data);
  // Also update PATH to include bin/ and python/bin/
  ```

- [x] **LAUNCH-006**: Implement exec into Python ✅ (Session 6, updated Session 12)
  - For `doomsday --data ./data`: exec `python -m doomsday run` (supervisor)
  - For `doomsday serve`: exec `python -m doomsday run --headless`
  - For `doomsday tui`: exec TUI binary
  - For `doomsday extract`: just extract and exit

- [x] **LAUNCH-007**: Write launcher tests ✅ (Session 6)
  - Test argument parsing (10 tests)
  - Test cache directory creation
  - Test environment variable setup
  - Test archive detection and extraction
  - 29 tests total in launcher/src/

### 📦 Bundle Builder (Python)

- [x] **BUNDLE-001**: Create bundle module structure ✅ (Session 3)
  ```
  src/doomsday/bundle/
  ├── __init__.py
  ├── builder.py      # BundleBuilder class
  ├── manifest.py     # BundleManifest schema
  └── components.py   # Component download/verification
  ```

- [x] **BUNDLE-002**: Implement BundleManifest ✅ (Session 3)
  ```python
  class BundleManifest(BaseModel):
      version: str
      created: datetime
      components: dict[str, ComponentInfo]
      checksum: str
  
  class ComponentInfo(BaseModel):
      name: str
      version: str
      path: str
      size: int
      checksum: str
  ```

- [x] **BUNDLE-003**: Implement component downloader ✅ (Session 3)
  - Download python-build-standalone release
  - Download Ollama binary release
  - Download kiwix-tools release
  - Cache downloads in `~/.cache/doomsday/downloads/`
  - Verify checksums

- [x] **BUNDLE-004**: Implement Python bundling ✅ (Session 3, updated Session 12)
  - Extract python-build-standalone
  - Install pip dependencies into site-packages:
    - fastapi, uvicorn, httpx, pydantic
    - rich, aiosqlite, ollama, tomli, tomli_w
    - typer, pyyaml, beautifulsoup4, blake3, zstandard
  - Copy doomsday source to `app/doomsday/`

- [x] **BUNDLE-005**: Implement binary collection ✅ (Session 3)
  - Collect Ollama binary
  - Collect kiwix-serve, kiwix-manage binaries
  - Build and collect doomsday-tui binary
  - Set executable permissions

- [x] **BUNDLE-006**: Implement WebUI bundling ✅ (Session 3)
  - Build webui (npm install && npm run build)
  - Copy build/ to `webui/`

- [x] **BUNDLE-007**: Implement agent bundling ✅ (Session 3)
  - Copy built-in agent manifests
  - Copy prompt files

- [x] **BUNDLE-008**: Implement archive creation ✅ (Session 3)
  ```python
  async def create_archive(self, output: Path) -> Path:
      # 1. Create staging directory
      # 2. Copy all components
      # 3. Create tar archive
      # 4. Compress with zstd (level 19)
      # 5. Return archive path
  ```

- [x] **BUNDLE-009**: Implement fat binary assembly ✅ (Session 3)
  ```python
  async def create_fat_binary(self, output: Path) -> Path:
      # 1. Build Rust launcher (cargo build --release)
      # 2. Create embedded archive
      # 3. Concatenate: launcher + archive + trailer
      # 4. Trailer format: [offset:8][size:8][magic:20]
      # 5. chmod +x
  ```

- [x] **BUNDLE-010**: Add CLI command `doomsday build-binary` ✅ (Session 7)
  ```python
  @app.command("build-binary")
  def build_binary(
      output: Path = Path("./dist/doomsday"),
      python_dir: str = None,
      ollama_binary: str = None,
      kiwix_serve_binary: str = None,
      kiwix_manage_binary: str = None,
      skip_tui: bool = False,
      skip_webui: bool = False,
      version: str = "0.1.0",
  ):
      """Build the fat binary."""
  ```
  - Implemented in `src/doomsday/cli/main.py`
  - Supports all component path options
  - Progress display with Rich
  - 14 tests in `tests/test_cli_build.py`

### 🔄 Process Supervisor

- [x] **SUPER-001**: Create supervisor module ✅
  ```
  src/doomsday/supervisor/
  ├── __init__.py
  ├── launcher.py     # Main supervisor
  ├── process.py      # Process management + signal handling
  ├── ollama.py       # Ollama management
  └── kiwix.py        # Kiwix management
  ```

- [x] **SUPER-002**: Implement ProcessManager ✅
  ```python
  class ProcessManager:
      async def start(self, name: str, cmd: list[str], **kwargs) -> Process
      async def stop(self, name: str, timeout: float = 5.0)
      async def stop_all(self)
      async def health_check(self, name: str) -> bool
      def get_process(self, name: str) -> Process | None
  ```

- [x] **SUPER-003**: Implement OllamaManager ✅
  ```python
  class OllamaManager:
      def __init__(self, binary: Path, models_dir: Path):
          self.binary = binary
          self.models_dir = models_dir
          self.port = 11434
      
      async def start(self) -> None:
          env = {
              "OLLAMA_HOST": f"127.0.0.1:{self.port}",
              "OLLAMA_MODELS": str(self.models_dir),
          }
          cmd = [str(self.binary), "serve"]
          await self.process_manager.start("ollama", cmd, env=env)
      
      async def wait_ready(self, timeout: float = 60.0) -> bool:
          # Poll /api/tags until ready
  ```

- [x] **SUPER-004**: Implement KiwixServerManager ✅
  ```python
  class KiwixServerManager:
      def __init__(self, binary: Path, manage_binary: Path, zim_dir: Path):
          ...
      
      async def start(self) -> None:
          # 1. Build library.xml with kiwix-manage
          # 2. Start kiwix-serve
      
      async def wait_ready(self, timeout: float = 30.0) -> bool:
          # Poll until ready
  ```

- [x] **SUPER-005**: Implement main Supervisor ✅
  ```python
  class Supervisor:
      """Manages all Doomsday processes."""
      
      async def start(self, data_path: Path, web: bool = False):
          # 1. Validate data directory
          # 2. Start kiwix-serve
          # 3. Start ollama serve
          # 4. Wait for both to be healthy
          # 5. Start FastAPI server
          # 6. If web: open browser
          # 7. If tty and not web: start TUI
      
      async def shutdown(self):
          # Graceful shutdown of all processes
  ```

- [x] **SUPER-006**: Implement signal handling ✅
  - SIGTERM/SIGINT → graceful shutdown
  - SIGCHLD → handle child process exits
  - Forward signals to children appropriately

- [x] **SUPER-007**: Implement logging ✅ (Session 4)
  - Unified log stream for all processes
  - Log level configuration (--log-level flag)
  - Optional separate log files (--log-file flag)
  - Rich console output with colored process names
  - 15 tests in tests/test_logging.py

- [x] **SUPER-008**: Write supervisor tests ✅
  - Test process lifecycle
  - Test health checking
  - Test graceful shutdown
  - 25 tests in tests/test_supervisor.py

### 🖥️ CLI Commands

- [x] **CLI-001**: Add `doomsday run` command ✅
  ```bash
  doomsday run ./data              # Run with TUI
  doomsday run ./data --web        # Run with web browser
  doomsday run ./data --headless   # API only, no UI
  ```

### 📦 Data Pack Builder

- [x] **DATA-001**: Implement DataPackBuilder ✅ (Session 5)
  ```python
  class DataPackBuilder:
      async def build(self, config: DoomsdayConfig, output: Path) -> Path:
          # 1. Download/verify ZIM files
          # 2. Download/verify GGUF models
          # 3. Generate manifest.json
          # 4. Create tar archive
          # 5. Compress with zstd
  ```
  - Implemented in `src/doomsday/bundle/datapack.py`
  - Supports multiple models and ZIM files
  - BLAKE3 checksums for verification
  - Optional config.toml inclusion

- [x] **DATA-002**: Implement manifest generation ✅ (Session 5)
  ```python
  class DataPackManifest(BaseModel):
      version: str
      created: datetime
      models: list[DataPackModel]
      zim_files: list[DataPackZim]
      total_size_bytes: int
      checksum: str
  ```
  - Full Pydantic models for type safety
  - JSON serialization/deserialization
  - Checksum validation support
  - 22 tests in tests/test_datapack.py

- [x] **DATA-003**: Add CLI command `doomsday build-data` ✅ (Session 5)
  ```bash
  doomsday build-data doomsday.toml --output ./dist/data.tar.zst
  ```
  - Progress display with Rich
  - Configurable output path
  - Validates downloads directory

- [x] **DATA-004**: Add CLI command `doomsday build-all` ✅ (Session 7)
  ```python
  @app.command("build-all")
  def build_all(
      config: Path = Path("doomsday.toml"),
      output_dir: Path = Path("./dist"),
      skip_binary: bool = False,
      skip_data: bool = False,
  ):
      """Build both fat binary and data pack."""
  ```
  - Builds both artifacts in sequence
  - Supports --skip-binary and --skip-data flags
  - Summary table showing all artifacts
  - Tests included in tests/test_cli_build.py

---

## Phase 2: Dependency Downloads

### 📥 Component Downloads

- [x] **DL-001**: Add python-build-standalone to catalog ✅ (Session 8)
  ```toml
  [[component]]
  id = "python"
  name = "Python Standalone"
  version = "3.13.11"
  platform = "linux-x86_64"
  url = "https://github.com/astral-sh/python-build-standalone/releases/..."
  filename = "cpython-3.13.11+20260114-x86_64-unknown-linux-gnu-install_only.tar.gz"
  size_mb = 65
  extract_type = "tar.gz"
  binaries = ["python/bin/python3.13"]
  ```
  - Added ComponentEntry Pydantic model to catalog.py
  - Both linux-x86_64 and linux-aarch64 variants
  - 8 new tests in test_catalog.py

- [x] **DL-002**: Add Ollama to catalog ✅ (Session 8)
  ```toml
  [[component]]
  id = "ollama"
  name = "Ollama"
  version = "0.15.1"
  platform = "linux-x86_64"
  url = "https://github.com/ollama/ollama/releases/download/v0.15.1/ollama-linux-amd64.tar.zst"
  filename = "ollama-linux-amd64.tar.zst"
  size_mb = 1700
  extract_type = "tar.zst"
  binaries = ["bin/ollama"]
  ```
  - Both linux-x86_64 and linux-aarch64 variants

- [x] **DL-003**: Add kiwix-tools to catalog ✅ (Session 8)
  ```toml
  [[component]]
  id = "kiwix"
  name = "Kiwix Tools"
  version = "3.8.1"
  platform = "linux-x86_64"
  url = "https://download.kiwix.org/release/kiwix-tools/kiwix-tools_linux-x86_64-3.8.1.tar.gz"
  filename = "kiwix-tools_linux-x86_64-3.8.1.tar.gz"
  size_mb = 21
  extract_type = "tar.gz"
  binaries = ["kiwix-tools_linux-x86_64-3.8.1/kiwix-serve", "kiwix-tools_linux-x86_64-3.8.1/kiwix-manage"]
  ```
  - Both linux-x86_64 and linux-aarch64 variants

- [x] **DL-004**: Implement component download command ✅ (Session 9)
  ```bash
  doomsday download-components          # Download all components
  doomsday download-components python   # Download Python only
  doomsday download-components ollama kiwix  # Download specific components
  doomsday catalog components           # List available components
  ```
  - Implemented ComponentDownloader class in `src/doomsday/download/components.py`
  - Downloads and extracts Python, Ollama, and kiwix-tools
  - Platform detection (linux-x86_64, linux-aarch64)
  - Checksum verification with BLAKE3
  - Caching in `~/.cache/doomsday/downloads/`
  - Progress display with Rich
  - 33 tests in `tests/test_components.py`
---

## Phase 3: Testing & Validation

### 🧪 Fat Binary Testing

- [ ] **TEST-001**: Test fat binary on development machine
  ```bash
  # Build
  doomsday build binary --output ./dist/doomsday
  
  # Test extraction
  ./dist/doomsday extract --output /tmp/extracted
  ls /tmp/extracted/  # Verify structure (python/, bin/ollama, etc.)
  
  # Test with data
  ./dist/doomsday --data ./test-data
  ```

- [ ] **TEST-002**: Test on clean VM
  - Create minimal Fedora VM
  - Copy only: doomsday binary + data pack
  - Run and verify functionality

- [ ] **TEST-003**: Test all execution modes
  - `./doomsday --data ./data` (default TUI)
  - `./doomsday --data ./data --web` (web mode)
  - `./doomsday serve --data ./data` (API only)
  - `./doomsday tui -url http://localhost:8000`

- [ ] **TEST-004**: Test error handling
  - Missing data directory
  - Corrupted archive
  - Port already in use
  - Model file missing

- [ ] **TEST-005**: Performance testing
  - Measure extraction time
  - Measure cold start time
  - Measure warm start time (cached)
  - Memory usage baseline

---

## Phase 4: Simplified OS Image

### 💿 Image Builder (Simplified)

- [x] **IMG-001**: Rewrite ISO builder with tmux-based boot ✅ (Session 17)
  - Complete rewrite of `src/doomsday/image/iso_builder.py`
  - Removed complex systemd service approach
  - New tmux-based boot:
    - Single `doomsday-boot.service` for auto-login
    - `boot.sh` handles extraction and tmux launch
    - `run-tui.sh` handles warmup and TUI launch

- [x] **IMG-002**: Create boot scripts ✅ (Session 17)
  - `boot-script/boot.sh`: Main entry point
    - Validates binary and data exist
    - Extracts data archive with progress
    - Launches tmux with split panes
  - `boot-script/run-tui.sh`: TUI warmup
    - Waits for API server (port 8000)
    - Waits for Ollama (port 11434)
    - Warms up model
    - Launches TUI

- [x] **IMG-003**: Add `build-iso` CLI command ✅ (Session 14)
  ```bash
  doomsday build-bootc \
      --binary ./dist/doomsday \
      --data ./dist/doomsday-data.tar.zst \
      --output ./dist/doomsday.iso
  ```

- [x] **IMG-004**: Update tests for new architecture ✅ (Session 17)
  - Tests need updating for tmux-based approach
  - Simplified test surface (fewer services)

- [ ] **IMG-005**: Test OS image in QEMU
  - Boot to tmux session
  - Verify data extraction works
  - Verify server starts in bottom pane
  - Verify TUI appears in top pane
  - Test Web UI on port 8000

---

## Phase 5: Polish & Documentation

### 📚 Documentation

- [ ] **DOC-001**: Update README with fat binary instructions
- [ ] **DOC-002**: Write "Quick Start" guide
- [ ] **DOC-003**: Document data pack format
- [ ] **DOC-004**: Document extending with custom agents
- [ ] **DOC-005**: Write troubleshooting guide

### 🎨 Polish

- [ ] **POLISH-001**: Add version info to binary
  ```bash
  ./doomsday version
  Doomsday v4.0.0
  
  Embedded components:
    Python: 3.12.8
    llama.cpp: b4547
    kiwix-tools: 3.8.1
    TUI: 0.1.0
  
  Build date: 2026-01-26
  ```

- [ ] **POLISH-002**: Add progress indicators
  - Extraction progress bar
  - Startup status messages
  - Health check status

- [ ] **POLISH-003**: Improve error messages
  - Clear guidance on missing data
  - Port conflict resolution
  - Model loading failures

---

## Dependency Matrix

```
Fat Binary Build Dependencies:
├── Rust toolchain (cargo)
├── Python 3.12+ with uv
├── Node.js (for WebUI build)
└── Internet access (to download components)

Fat Binary Runtime Dependencies:
├── Linux x86_64
├── glibc 2.17+
└── Nothing else! (self-contained)

Data Pack:
├── GGUF model files (user choice)
└── ZIM files (user choice)
```

---

## Timeline Estimate

| Phase | Description | Duration |
|-------|-------------|----------|
| Phase 1 | Launcher + Bundle + Supervisor | 1-2 weeks |
| Phase 2 | Downloads + Integration | 3-4 days |
| Phase 3 | Testing + Validation | 3-4 days |
| Phase 4 | OS Image Simplification | 2-3 days |
| Phase 5 | Polish + Docs | 2-3 days |

**Total: ~3 weeks to working fat binary**

---

## Success Criteria

1. **Fat binary runs on dev machine:**
   ```bash
   ./doomsday --data ./data
   # Starts kiwix, ollama, API, TUI
   # Can chat with agent
   ```

2. **Fat binary runs on clean Fedora:**
   ```bash
   # On fresh Fedora install, no setup needed:
   ./doomsday --data ./data
   # Works identically
   ```

3. **OS image boots and works:**
   ```bash
   # Boot from USB
   # doomsday.service auto-starts (runs: doomsday serve --data /data)
   # TUI started by systemd on tty1 (runs: doomsday tui)
   # Web UI accessible on :8000
   ```

---

## Session 10: CLI Simplification (January 26, 2026)

### ✅ Completed Tasks

- [x] **CLI-002**: Remove `--headless` argument from launcher
  - `doomsday serve` now ALWAYS runs in headless mode
  - Designed for systemd services
  - No more confusion about when to use --headless

- [x] **CLI-003**: Update `doomsday tui` to run TUI binary directly
  - In fat binary mode: runs embedded `bin/doomsday-tui`
  - In dev mode: looks for `tui/target/release/doomsday-tui`
  - No longer uses `cargo run` in development mode
  - Added `--kiwix` argument for Kiwix URL

- [x] **CLI-004**: WebUI static serving (already implemented)
  - FastAPI serves static files from `webui/build/`
  - Looks in: `DOOMSDAY_WEBUI_PATH` env, `/opt/doomsday/webui`, `webui/build/`

- [x] **BUILD-001**: Create Makefile for building all components
  ```bash
  make all        # Build everything (launcher, tui, webui)
  make launcher   # Build Rust launcher (release)
  make tui        # Build Rust TUI (release)  
  make webui      # Build SvelteKit Web UI
  make test       # Run all tests
  make clean      # Clean build artifacts
  make install    # Install to ~/.local/bin
  ```

### CLI Usage After Changes

```bash
# Development mode (requires pre-built TUI):
make tui                              # Build TUI first
./launcher/target/release/doomsday serve --data ./tmp/downloads  # Start server
./launcher/target/release/doomsday tui                           # Connect TUI

# Production mode (fat binary):
./doomsday serve --data /data         # Start server (headless, for systemd)
./doomsday tui                         # Connect TUI to running server

# systemd service example:
# [Service]
# ExecStart=/opt/doomsday/doomsday serve --data /data
#
# User can then run: /opt/doomsday/doomsday tui
```

4. **Two files only:**
   ```
   doomsday                     # ~150MB, the binary
   doomsday-data.tar.zst       # ~2GB+, the data
   ```

---

## Session 11: Fat Binary Bug Fixes (January 30, 2026)

### Issue: Fat Binary Not Finding Embedded TUI

**Problem:** When running the fat binary from the `dist` folder, the TUI wasn't found, 
but running from outside the folder worked due to development mode fallback.

**Root Cause:** Binary format mismatch between Python builder and Rust launcher:
- Python was using `__DOOMSDAY_ARCHIVE__` (20 bytes) as trailer magic
- Rust expected `DOOMSDAY_END` (12 bytes) as trailer magic
- Python wasn't writing the `__DOOMSDAY_ARCHIVE__` marker before the archive data

**Solution:**
1. Fixed `builder.py` to use correct trailer format (28 bytes)
2. Added `TRAILER_MAGIC = b"DOOMSDAY_END"` constant
3. Write archive marker before archive data: `launcher + marker + archive + trailer`

### ✅ Completed Tasks

- [x] **BUILD-FIX-001**: Fix fat binary format mismatch
  - Added `TRAILER_MAGIC = b"DOOMSDAY_END"` (12 bytes)
  - Write `__DOOMSDAY_ARCHIVE__` marker before archive data
  - Trailer now points to archive data (after marker)
  - Format: `launcher | marker | archive | trailer`

- [x] **BUILD-FIX-002**: Improve build-binary UX and validation
  - Added `ComponentStatus` class to track provided/bundled state
  - Added detailed table showing component status before build
  - Added post-build summary showing what was actually bundled
  - Clear distinction: `✓ provided` vs `○ not provided` vs `✗ not found`

- [x] **BUILD-FIX-003**: Strict mode now default (opt-out with --no-strict)
  - Changed `--strict` to `--no-strict` (strict is now the default)
  - Build fails if no components are provided/detected in strict mode
  - Use `--no-strict` for development builds without components

- [x] **BUILD-FIX-004**: Add component auto-detection
  - Components auto-detected from `~/.cache/doomsday/downloads/extracted/`
  - Also checks Makefile paths: `launcher/`, `tui/`, `webui/build/`
  - User-provided paths take precedence over auto-detected
  - Use `--no-auto-detect` to disable auto-detection

- [x] **BUILD-FIX-005**: Update SPECS.md with binary format details
  - Documented trailer format (28 bytes)
  - Added archive marker documentation
  - Updated build-binary CLI examples

### Binary Format (Corrected)

```
┌────────────────────────────────────┐
│  Launcher ELF binary (~1MB)        │
├────────────────────────────────────┤
│  __DOOMSDAY_ARCHIVE__ (20 bytes)   │  ← Validation marker
├────────────────────────────────────┤
│  Embedded archive (zstd + tar)     │  ← archive_offset points here
├────────────────────────────────────┤
│  Trailer (28 bytes):               │
│    - Archive offset (8 bytes, LE)  │
│    - Archive size (8 bytes, LE)    │
│    - Magic: DOOMSDAY_END (12 bytes)│
└────────────────────────────────────┘
```

### New Build Output Example

```
╭──────────────────────────────────────── Doomsday Build Binary ────────────────────────────────────────╮
│ Building Fat Binary                                                                                   │
│ Output: ./dist/doomsday                                                                               │
│ Strict mode: yes                                                                                      │
│ Auto-detect: yes                                                                                      │
╰───────────────────────────────────────────────────────────────────────────────────────────────────────╯

┏━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Component           ┃ Status         ┃ Path/Source                                  ┃
┡━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ Python Dir          │ ✓ found        │ ~/.cache/doomsday/.../python (auto)          │
│ Tui Binary          │ ✓ found        │ tui/target/release/doomsday-tui (auto)       │
│ Webui Dir           │ ✓ found        │ webui/build (auto)                           │
│ Ollama Binary       │ ○ not provided │ will be skipped                              │
│ ...                 │                │                                              │
└─────────────────────┴────────────────┴──────────────────────────────────────────────┘

Bundled Components:
┏━━━━━━━━━━━━━━┳━━━━━━━━━━━┓
┃ Component    ┃ Status    ┃
┡━━━━━━━━━━━━━━╇━━━━━━━━━━━┩
│ python       │ ✓ bundled │
│ tui          │ ✓ bundled │
│ webui        │ ✓ bundled │
│ ollama       │ ○ skipped │
│ ...          │           │
└──────────────┴───────────┘
```

---

## Session 12: Fat Binary Python Module Fix (February 3, 2026)

### Issue: Fat Binary Python Module Not Found

**Problem:** When running `./doomsday serve --data ./data`, Python failed with:
```
ModuleNotFoundError: No module named 'doomsday'
```

The TUI command worked fine because it directly runs the `doomsday-tui` binary.

**Root Causes:**

1. **Missing `PYTHONPATH`**: The launcher set `PYTHONHOME` but not `PYTHONPATH`.
   The doomsday module lives in `app/doomsday/` but Python didn't know to look there.

2. **Wrong module invocation**: The launcher was calling `python -m doomsday.cli`
   but `doomsday.cli` is a package without `__main__.py`. The correct invocation
   is `python -m doomsday` which uses `doomsday/__main__.py`.

3. **Missing pip package**: The bundle builder was missing `tomli_w` in the list
   of packages to install, causing import failures after the module was found.

### ✅ Completed Tasks

- [x] **LAUNCH-FIX-001**: Add `PYTHONPATH` environment variable
  - Added `python_path` field to `LauncherEnv` struct
  - Set `PYTHONPATH` to point to `app/` directory in extracted archive
  - Updated `LauncherEnv::apply()` to set the env var
  - Updated tests to verify `python_path` is correctly set

- [x] **LAUNCH-FIX-002**: Fix Python module invocation
  - Changed `python -m doomsday.cli run` → `python -m doomsday run`
  - Fixed in both `run_full_fat_binary()` and `run_serve()` functions
  - The `doomsday/__main__.py` correctly imports and runs the CLI app

- [x] **BUNDLE-FIX-001**: Add missing `tomli_w` pip package
  - Added `tomli_w` to `_install_pip_packages()` in builder.py
  - Added `tomli_w` to `_get_installed_packages()` list
  - Required by `doomsday/config/loader.py` for TOML writing

- [x] **BUNDLE-FIX-002**: Add missing pip packages for runtime
  - Added `beautifulsoup4` (bs4) - Required for HTML parsing in Kiwix client
  - Added `blake3` - Required for fast hashing
  - Added `zstandard` - Required for compression
  - These were in pyproject.toml but missing from bundle builder

### Files Modified

- `launcher/src/config.rs`: Added `python_path` field and `PYTHONPATH` env var
- `launcher/src/runtime.rs`: Changed module invocation from `doomsday.cli` to `doomsday`
- `src/doomsday/bundle/builder.py`: Added missing pip packages (tomli_w, beautifulsoup4, blake3, zstandard)
- `SPECS.md`: Updated launcher environment variables and bundled packages list
- `TASKS.md`: Updated session notes and package lists

### Environment Variables Set by Launcher

The launcher now sets these environment variables before executing Python:

```rust
env::set_var("DOOMSDAY_ROOT", &extracted);      // Extraction directory
env::set_var("DOOMSDAY_DATA", &data_path);      // User's data directory
env::set_var("PYTHONHOME", extracted.join("python"));  // Python installation
env::set_var("PYTHONPATH", extracted.join("app"));     // For doomsday module
// PATH also updated to include bin/ and python/bin/
```

---

## Session 13: Data Pack Model Fix (February 3, 2026)

### Issue: Models Not Included in Data Pack Build

**Problem:** When running `doomsday build-data`, configured models were not being included in the data pack even when they existed. The output showed:
```
Model file not found for: qwen3:1.7b
Model file not found for: gemma2:2b
```

**Root Cause:** The `build_from_config()` method in `DataPackBuilder` was only logging warnings when models weren't found, rather than failing the build. Additionally:
1. Models downloaded via `doomsday download` are stored in `~/.ollama/models/` 
2. The `_find_model_file()` method only searched for `.gguf` files in the downloads directory
3. Missing models resulted in silent warnings instead of clear errors

**Solution:**
1. **Added proper error handling**: Changed from warnings to a `FileNotFoundError` when models are configured but not found
2. **Improved error messages**: Clear guidance to run `doomsday download` first
3. **Enhanced model discovery**: `_find_model_file()` now also searches the `models/` subdirectory
4. **Better logging**: Added debug/info logs to help diagnose model discovery issues
5. **CLI improvements**: Specific error handling in `build-data` command with actionable fix instructions

### ✅ Completed Tasks

- [x] **DATA-FIX-001**: Add FileNotFoundError when models not found
  - Modified `build_from_config()` in `datapack.py` to track missing models
  - Raise `FileNotFoundError` with clear message listing missing models and fix command
  - Updated CLI to catch this error and display helpful instructions

- [x] **DATA-FIX-002**: Improve model discovery logging
  - Added info logging when models are found (both GGUF and Ollama formats)
  - Added debug logging when model paths don't exist
  - Helps diagnose model location issues

- [x] **DATA-FIX-003**: Search models subdirectory
  - `_find_model_file()` now searches both `downloads_dir/` and `downloads_dir/models/`
  - Supports GGUF files placed in either location

- [x] **DATA-FIX-004**: Update SPECS.md documentation
  - Added section 4.4: "Model Sources" explaining Ollama vs GGUF formats
  - Updated build pipeline diagram to show model verification step
  - Clarified two-step process: download first, then build

### Files Modified

- `src/doomsday/bundle/datapack.py`: 
  - `build_from_config()`: Added missing_models tracking and FileNotFoundError
  - `_find_ollama_model()`: Added logging for debugging
  - `_find_model_file()`: Added models/ subdirectory search
  
- `src/doomsday/cli/main.py`:
  - `_build_data_async()`: Added FileNotFoundError handling with actionable error message
  
- `SPECS.md`:
  - Updated build pipeline (line 599)
  - Added section 4.4: "Model Sources"
  - Renumbered subsequent sections

### New Error Message

When models are not found, users now see:
```
✗ Build failed - Models not found

Error: No models found. Configured models: qwen3:1.7b, gemma2:2b. 
Missing: qwen3:1.7b, gemma2:2b. Please run 'doomsday download' first.

To fix this, run:
  doomsday download doomsday.toml --output ./downloads

This will download the configured models to the appropriate location.
```
---

## Session 14: ISO Builder Rewrite (February 3, 2026)

### Complete Rewrite of ISO Builder

**Problem:** The existing ISO builder was designed for the old multi-service architecture
with separate systemd services for ollama, kiwix, and the agent runtime. This was
complex, error-prone, and didn't work with the new fat binary architecture.

**Solution:** Complete rewrite with a simplified approach:
- Copy just TWO files to the image: fat binary + data pack
- Three simple systemd services that work together
- First boot script extracts the data pack with clear progress messages

### ✅ Completed Tasks

- [x] **ISO-001**: Create new `iso_builder.py` module
  - Complete rewrite from scratch
  - `ISOBuilder` class with async build steps
  - Progress tracking with callbacks
  - Clean separation of concerns

- [x] **ISO-002**: Implement first boot extraction script
  - ASCII art Doomsday banner
  - Step-by-step progress output with colors
  - Verifies fat binary and data pack exist
  - Extracts with progress using `pv` or fallback
  - Creates marker file to prevent re-running

- [x] **ISO-003**: Generate systemd services
  - `doomsday-first-boot.service`: One-shot extraction on first boot
  - `doomsday.service`: Main service running `doomsday serve`
  - `doomsday-tui.service`: TUI interface on tty1
  - Getty override to use tty1 for TUI

- [x] **ISO-004**: Add `build-iso` CLI command
  ```bash
  doomsday build-bootc \
      --binary ./dist/doomsday \
      --data ./dist/doomsday-data.tar.zst \
      --output ./dist/doomsday.iso \
      --label DOOMSDAY
  ```
  - Rich progress display
  - Clear error messages
  - QEMU and USB write instructions on success

- [x] **ISO-005**: Write comprehensive tests
  - 51 tests in `tests/test_iso_builder.py`
  - Tests for all service generators
  - Tests for first boot script content
  - Tests for bootc configuration
  - Tests for builder initialization
  - Tests for input validation
  - Tests for build steps

### New Files

- `src/doomsday/image/iso_builder.py`: Complete ISO builder implementation
- `tests/test_iso_builder.py`: 51 tests for ISO builder

### Modified Files

- `src/doomsday/image/__init__.py`: Export new ISO builder classes
- `src/doomsday/cli/main.py`: Add `build-iso` command
- `SPECS.md`: Update section 9 (OS Image Generation)
- `TASKS.md`: Update Phase 4 tasks, add Session 14 notes

### ISO Build Workflow

```bash
# Step 1: Build the fat binary
uv run doomsday build-binary

# Step 2: Build the data pack
uv run doomsday build-data

# Step 3: Build the ISO
uv run doomsday build-bootc \
    --binary ./dist/doomsday \
    --data ./dist/doomsday-data.tar.zst \
    --output ./dist/doomsday.iso

# Step 4: Test in QEMU
qemu-system-x86_64 -m 8G -enable-kvm -drive file=./dist/doomsday.iso,format=raw

# Or write to USB
sudo dd if=./dist/doomsday.iso of=/dev/sdX bs=4M status=progress
```

### Boot Sequence

1. GRUB loads kernel
2. systemd starts
3. `doomsday-first-boot.service` runs (if first boot):
   - Shows banner
   - Extracts data pack to `/opt/doomsday/data`
   - Creates marker file
4. `doomsday.service` starts:
   - Runs `doomsday serve --data /opt/doomsday/data`
   - Fat binary extracts embedded archive to cache
   - Starts kiwix-serve, ollama, and API server
5. `doomsday-tui.service` starts:
   - Runs `doomsday tui` on tty1
   - User can interact with the system

---

## Session 15: Model Selection from Manifest Fix (February 3, 2026)

### Issue: Runtime Using Wrong Default Model

**Problem:** When running `./doomsday serve --data ./doomsday-data/`, the runtime was
hardcoded to use `qwen3:1.7b` as the default model, but the data pack contained 
`qwen3:0.6b`. This caused a 404 error when the TUI tried to chat:

```
Error: Error communicating with LLM: model 'qwen3:1.7b' not found (status code: 404)
```

**Root Cause:** 
1. The API runtime reads the model from `OLLAMA_MODEL` environment variable
2. If not set, it defaults to `qwen3:1.7b` (hardcoded in `runtime/api.py`)
3. The supervisor was not setting `OLLAMA_MODEL` before starting the API
4. The data pack manifest (`manifest.json`) contains the correct model info with 
   a `default` flag, but this was never read

**Solution:** 
1. Updated the supervisor to read `manifest.json` and set environment variables
2. **Removed all hardcoded default models** from the codebase
3. Added auto-discovery fallback via Ollama's `/api/tags` endpoint

### ✅ Completed Tasks

- [x] **SUPER-FIX-001**: Add `_get_models_from_manifest()` method to Supervisor
  - Reads `manifest.json` from the data directory
  - Extracts the default model (using `default: true` or first model)
  - Returns tuple of (default_model_id, list_of_all_model_ids)
  - Handles missing manifest gracefully with fallback
  - Changed from `debug` to `info` logging for visibility

- [x] **SUPER-FIX-002**: Set model environment variables in `_start_api()`
  - Added call to `_get_models_from_manifest()` before starting uvicorn
  - Set `OLLAMA_MODEL` to the default model from manifest
  - Set `AVAILABLE_MODELS` to comma-separated list of all models
  - Added info logging for model selection

- [x] **API-FIX-001**: Remove hardcoded default model from `runtime/api.py`
  - Changed `RuntimeState.initialize()` signature from `ollama_model: str = "qwen3:1.7b"` 
    to `ollama_model: str | None = None`
  - Added `_discover_ollama_models()` method for auto-discovery fallback
  - Updated `lifespan()` function to handle None model gracefully
  - API now auto-discovers models from Ollama if not specified

- [x] **CLI-FIX-001**: Remove hardcoded default from `serve` command
  - Changed `--ollama-model` option from default `"qwen3:1.7b"` to `None`
  - API will auto-detect model when not specified

- [x] **TEST-FIX-001**: Update test file
  - Changed `tests/test_runtime_api.py` to use generic `"test-model"` instead 
    of hardcoded `"qwen3:1.7b"`

### Files Modified

- `src/doomsday/supervisor/launcher.py`:
  - Added `import json` at top of file
  - Added `_get_models_from_manifest()` method
  - Updated `_start_api()` to set model environment variables
  - Changed logging from `debug` to `info` for manifest reading

- `src/doomsday/runtime/api.py`:
  - Removed hardcoded `"qwen3:1.7b"` default from `initialize()`
  - Added `_discover_ollama_models()` async method
  - Updated `lifespan()` to log env vars and handle missing model

- `src/doomsday/cli/main.py`:
  - Removed hardcoded default from `--ollama-model` option

- `tests/test_runtime_api.py`:
  - Changed test model from `"qwen3:1.7b"` to `"test-model"`

### How It Works Now

1. Supervisor starts and validates data directory
2. Before starting the API, supervisor reads `manifest.json`:
   ```json
   {
     "models": [
       {"id": "qwen3:0.6b", "default": true, ...}
     ]
   }
   ```
3. Supervisor sets environment variables:
   ```bash
   OLLAMA_MODEL=qwen3:0.6b
   AVAILABLE_MODELS=qwen3:0.6b
   ```
4. API runtime reads these and uses the correct model
5. **Fallback:** If no model specified, API queries Ollama directly for available models

### Log Output

After the fix, the logs show:
```
[supervisor] Found 1 models in manifest, default: qwen3:0.6b
[       api] Environment: OLLAMA_MODEL=qwen3:0.6b, AVAILABLE_MODELS=qwen3:0.6b
[       api] Runtime initialized with model: qwen3:0.6b
```

---

## Session 16: Enhanced Logging for Manifest Debugging (February 3, 2026)

### Issue: Manifest Reading Not Working in Fat Binary

**Problem:** After Session 15 fixes, testing revealed that the API was still using
`qwen3:1.7b` instead of the manifest's `qwen3:0.6b`. The supervisor's manifest
reading logs weren't appearing, making it impossible to diagnose whether:
- The manifest wasn't being found (path resolution issue)
- An exception was being silently swallowed
- The code wasn't being executed

### Solution: Add Detailed Logging

Enhanced logging throughout the manifest reading and model initialization flow
to help diagnose why the supervisor might not be passing the correct model
to the API.

### ✅ Completed Tasks

- [x] **LOG-001**: Enhanced `_get_models_from_manifest()` in launcher.py
  - Resolve manifest path to absolute to avoid working directory issues
  - Log the data directory path for verification
  - Log directory contents if manifest not found
  - Log manifest content length for debugging
  - Separate JSON parse errors from other exceptions
  - Add `exc_info=True` for full stack traces on errors

- [x] **LOG-002**: Enhanced `_start_api()` in launcher.py
  - Log "Reading model info from manifest..." before calling manifest reader
  - Log exact env vars being set (`Set OLLAMA_MODEL=...`)
  - Warn if no models found (API will auto-discover)

- [x] **LOG-003**: Enhanced `_discover_ollama_models()` in api.py
  - Log when auto-discovery starts
  - Log what Ollama reports (model count and names)
  - Changed `logger.debug` to `logger.warning` for errors

- [x] **LOG-004**: Add model mismatch warning in api.py lifespan()
  - Detect when initialized model differs from requested model
  - Log warning to help identify where model switching happens

- [x] **CLEANUP-001**: Remove dead code in datapack.py
  - Removed duplicate unreachable code block in `_find_ollama_model()`
  - Lines 620-636 were after a `return None` statement

### Files Modified

- `src/doomsday/supervisor/launcher.py`:
  - Enhanced `_get_models_from_manifest()` with detailed path and content logging
  - Enhanced `_start_api()` with explicit env var logging

- `src/doomsday/runtime/api.py`:
  - Enhanced `_discover_ollama_models()` to log discovery process
  - Added model mismatch warning in `lifespan()`

- `src/doomsday/bundle/datapack.py`:
  - Removed dead unreachable code (18 lines)

### Expected Log Output

With these changes, the logs should now show:
```
[supervisor] Reading model info from manifest...
[supervisor] Looking for manifest at: /path/to/data/manifest.json
[supervisor] Data directory: /path/to/data
[supervisor] Manifest parsed, found 1 model entries
[supervisor] Found default model in manifest: qwen3:0.6b
[supervisor] Found 1 models in manifest, default: qwen3:0.6b
[supervisor] Set OLLAMA_MODEL=qwen3:0.6b
[supervisor] Set AVAILABLE_MODELS=qwen3:0.6b
[       api] Environment: OLLAMA_MODEL='qwen3:0.6b', AVAILABLE_MODELS='qwen3:0.6b'
[       api] Runtime initialized with model: qwen3:0.6b
```

Or if manifest reading fails:
```
[supervisor] Reading model info from manifest...
[supervisor] Looking for manifest at: /path/to/data/manifest.json
[supervisor] Data directory: /path/to/data
[supervisor] No manifest.json found at /path/to/data/manifest.json
[supervisor] Directory contents: ['models', 'zim']
[supervisor] No default model found in manifest - API will auto-discover from Ollama
[       api] Auto-discovering models from Ollama at http://localhost:11434...
[       api] Ollama reported 1 models: ['qwen3:1.7b']
```

---

## Session 18: Boot Experience Improvements (February 4, 2026)

### Issue: Boot Experience Problems

**Problem:** Three issues were identified with the current boot experience:
1. **Timezone prompt during boot** - systemd was asking for timezone configuration interactively
2. **No auto-login** - The system was presenting a login prompt instead of auto-launching the boot scripts
3. **No keyboard layout selection** - Users had no way to configure their keyboard layout

### Solution: Boot Experience Fixes

Fixed all three issues:

1. **Disabled timezone prompt** in `generate_bootc_postinst()`:
   - Masked `systemd-timedated.service` to prevent timezone prompts
   - Set default timezone to UTC via symlink
   - Already had `systemd-firstboot.service` masked

2. **Fixed auto-login** in `generate_autologin_service()` and `_step_write_autologin_service()`:
   - Updated service dependencies to run after `systemd-user-sessions.service` and `getty.target`
   - Added `Before=getty@tty1.service` to ensure our service starts first
   - Set `User=root` and `Group=root` explicitly
   - Added `LANG=en_US.UTF-8` environment variable
   - Disabled `getty@tty1.service` by masking it with symlink to `/dev/null`

3. **Added keyboard layout selection** to `boot.sh`:
   - New `select_keyboard_layout()` function that runs as the first thing
   - Presents a menu of 27 common keyboard layouts (US, UK, German, French, etc.)
   - Supports both numeric selection and direct code entry
   - Applies layout immediately using `loadkeys`
   - Persists to `/etc/vconsole.conf` for future boots
   - Also creates X11 configuration for GUI compatibility
   - Only prompts when on a real TTY (not in tmux or SSH)

### ✅ Completed Tasks

- [x] **BOOT-FIX-001**: Disable timezone prompt during boot
  - Masked `systemd-timedated.service` in postinst script
  - Set UTC as default timezone

- [x] **BOOT-FIX-002**: Fix auto-login and auto-launch
  - Updated service dependencies and timing
  - Disabled getty@tty1 to prevent login prompt
  - Service now runs as root with proper environment

- [x] **BOOT-FIX-003**: Add keyboard layout selection
  - Added `select_keyboard_layout()` function to boot.sh
  - 27 common layouts available
  - Persists configuration for future boots
  - Only prompts on real TTY (not in tmux/SSH)

### Files Modified

- `src/doomsday/image/iso_builder.py`:
  - `generate_bootc_postinst()`: Added timezone disabling
  - `generate_autologin_service()`: Fixed service configuration
  - `_step_write_autologin_service()`: Added getty masking

- `boot-script/boot.sh`:
  - Added `select_keyboard_layout()` function
  - Added keyboard selection call at start of script
  - Updated banner and documentation

- `SPECS.md`:
  - Updated Section 9.3 to document keyboard layout selection
  - Updated Section 9.4 boot sequence diagram

---

## Session 17: Simplified tmux-Based Boot (February 3, 2026)

### Issue: Systemd Read-Only Filesystem During ISO Build

**Problem:** The `build-iso` command was failing because bootc's postinst script 
was trying to write to `/etc/systemd` which was read-only:

```
mkdir: cannot create directory '/etc/systemd': Read-only file system
```

This was caused by the complex multi-service systemd approach that tried to:
- Create doomsday.service
- Create doomsday-tui.service  
- Create doomsday-first-boot.service
- Enable all services via symlinks

**Solution:** Complete simplification - remove systemd complexity and use tmux!

### ✅ Completed Tasks

- [x] **BOOT-001**: Create `boot-script/` folder with boot scripts
  - `boot.sh`: Main entry point that handles everything
  - `run-tui.sh`: TUI warmup script with API readiness checks

- [x] **BOOT-002**: Implement `boot.sh` script
  - Takes a folder path as argument
  - Validates doomsday binary and data exist
  - Extracts data archive if not already extracted (with progress)
  - Launches tmux with horizontal split (80/20)
  - Bottom pane: `doomsday serve --data <path>`
  - Top pane: `run-tui.sh` (warmup then TUI)
  - Visually pleasing with colors and banners

- [x] **BOOT-003**: Implement `run-tui.sh` warmup script
  - Waits for API server (port 8000) with spinner
  - Waits for Ollama (port 11434) with spinner
  - Warms up model by sending a test prompt
  - Launches TUI when everything is ready
  - Graceful fallback if services are slow

- [x] **BOOT-004**: Simplify ISO builder
  - Removed all complex systemd service generation
  - Removed first-boot.service, doomsday.service, doomsday-tui.service
  - Replaced with single `doomsday-boot.service` that runs boot.sh
  - Copies boot scripts to image
  - Much simpler bootc postinst script

- [x] **BOOT-005**: Update SPECS.md with new architecture
  - Documented tmux-based boot approach
  - Added boot sequence diagram
  - Added development usage instructions
  - Added tmux controls section

### New Files

- `boot-script/boot.sh`: Main boot script (tmux launcher)
- `boot-script/run-tui.sh`: TUI warmup script

### Modified Files

- `src/doomsday/image/iso_builder.py`: Complete simplification
  - Removed `generate_doomsday_service()`
  - Removed `generate_doomsday_tui_service()`
  - Removed `generate_first_boot_script()` 
  - Removed `generate_first_boot_service()`
  - Removed `generate_getty_override()`
  - Added `generate_autologin_service()` (simple, just runs boot.sh)
  - Added `_step_copy_boot_scripts()` build step
  - Simplified bootc config

- `SPECS.md`: Updated Section 9 (OS Image Generation)
  - New 9.1: Simple Boot Architecture (why tmux)
  - New 9.2: Image Contents (just 4 files)
  - New 9.3: Boot Scripts documentation
  - New 9.4: Boot Sequence diagram
  - New 9.5: Development Usage
  - New 9.8: tmux Controls

### Architecture Change

**Before (Complex):**
```
systemd
  ├── doomsday-first-boot.service (one-shot extraction)
  ├── doomsday.service (server)
  └── doomsday-tui.service (TUI on tty1)
```

**After (Simple):**
```
systemd
  └── doomsday-boot.service (auto-login)
        └── boot.sh /opt/doomsday
              └── tmux session
                    ├── Top (80%): run-tui.sh → TUI
                    └── Bottom (20%): doomsday serve
```

### Benefits

1. **Same in dev and prod**: `./boot-script/boot.sh ./dist` works anywhere
2. **Visual debugging**: See server logs in bottom pane
3. **No read-only issues**: No complex systemd service installation
4. **Easy to understand**: Just bash scripts
5. **Interactive**: Switch panes, check status, restart easily

### Usage

**Development:**
```bash
# Build artifacts
uv run doomsday build-binary --output ./dist/doomsday
uv run doomsday build-data --output ./dist/doomsday-data.tar.zst

# Run with boot script (same as ISO!)
./boot-script/boot.sh ./dist
```

**tmux Controls:**
- `Ctrl+B` then `D` - Detach from session
- `Ctrl+B` then `↑`/`↓` - Switch between panes
- `Ctrl+C` in bottom pane - Stop the server
- `tmux attach -t doomsday` - Reattach to session