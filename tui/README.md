# Doomsday TUI (Rust)

A fast, reliable terminal user interface for the Doomsday Agent Runtime, written in Rust.

## Overview

This is a standalone Rust-based TUI client that communicates with the Doomsday Agent Runtime API. It provides a responsive chat interface with support for multiple agents and models.

## Features

- 🚀 **Fast** — Native binary, instant startup
- 🔒 **Reliable** — Strong type system, no runtime panics
- 📦 **Single Binary** — No Python environment needed at runtime
- ⌨️ **Vim-style** — j/k navigation, command mode
- 🎨 **Dark Theme** — Easy on the eyes
- 📡 **Streaming** — Real-time response streaming via SSE

## Prerequisites

- Doomsday Agent Runtime running at `http://localhost:8000`
- Ollama with qwen3:1.7b (or other model)
- Kiwix server at `http://localhost:8080`

## Building

```bash
# Debug build
cargo build

# Release build (optimized)
cargo build --release

# Install to ~/.cargo/bin
cargo install --path .
```

## Usage

```bash
# Start with default settings
doomsday-tui

# Specify API URL
doomsday-tui --api-url http://localhost:8000

# Enable debug logging
doomsday-tui --debug
```

## Keybindings

| Key | Action |
|-----|--------|
| `Tab` | Cycle agents |
| `m` | Model selector |
| `n` | New conversation |
| `j` / `k` | Scroll down/up |
| `g` / `G` | Top/bottom |
| `Enter` | Send message |
| `?` | Help |
| `q` | Quit |

## Commands

Type `:` to enter command mode:

- `:model <id>` — Switch model
- `:kiwix [query]` — Open Kiwix browser
- `:quit` — Exit

## Testing

```bash
# Unit tests
cargo test

# Integration tests (requires running server)
# First: uv run doomsday serve
cargo test --test api_integration -- --test-threads=1 --nocapture
```

## Project Structure

```
tui/
├── src/
│   ├── api.rs      # HTTP API client
│   ├── app.rs      # Application state
│   ├── events.rs   # Event handling
│   ├── ui.rs       # UI rendering
│   └── widgets.rs  # Custom widgets
└── tests/
    └── api_integration.rs  # API tests
```

## Status

This project is in early development. The API client and integration tests are complete. The TUI implementation is in progress.

See [TASKS.md](TASKS.md) for detailed progress.

## License

MIT
