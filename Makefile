# Doomsday OS Makefile
#
# Builds all components: launcher, TUI, and Web UI
#
# Usage:
#   make all       - Build everything (default)
#   make launcher  - Build the Rust launcher
#   make tui       - Build the Rust TUI
#   make webui     - Build the SvelteKit Web UI
#   make clean     - Clean all build artifacts
#   make test      - Run all tests
#   make dev       - Start development server (API only)
#   make help      - Show this help

.PHONY: all launcher tui webui clean test dev help install

# Default target
all: launcher tui webui

# ============================================================
# Build Targets
# ============================================================

## Build the Rust launcher (release mode)
launcher:
	@echo "Building launcher..."
	cd launcher && cargo build --release
	@echo "Launcher built: launcher/target/release/doomsday"

## Build the Rust TUI (release mode)
tui:
	@echo "Building TUI..."
	cd tui && cargo build --release
	@echo "TUI built: tui/target/release/doomsday-tui"

## Build the SvelteKit Web UI
webui:
	@echo "Building Web UI..."
	cd webui && npm install && npm run build
	@echo "Web UI built: webui/build/"

# ============================================================
# Development Targets
# ============================================================

## Build in debug mode (faster compilation)
debug: launcher-debug tui-debug webui

launcher-debug:
	@echo "Building launcher (debug)..."
	cd launcher && cargo build
	@echo "Launcher built: launcher/target/debug/doomsday"

tui-debug:
	@echo "Building TUI (debug)..."
	cd tui && cargo build
	@echo "TUI built: tui/target/debug/doomsday-tui"

## Start development server (requires external Ollama and Kiwix)
dev:
	@echo "Starting development server..."
	uv run doomsday serve

## Start full development stack with supervisor
dev-full:
	@echo "Starting full development stack..."
	uv run doomsday run ./tmp/downloads --skip-ollama --skip-kiwix

# ============================================================
# Test Targets
# ============================================================

## Run all tests
test: test-python test-launcher test-tui

## Run Python tests
test-python:
	@echo "Running Python tests..."
	uv run pytest tests/ -v

## Run launcher tests
test-launcher:
	@echo "Running launcher tests..."
	cd launcher && cargo test

## Run TUI tests
test-tui:
	@echo "Running TUI tests..."
	cd tui && cargo test

## Run TUI integration tests (requires running API server)
test-tui-integration:
	@echo "Running TUI integration tests..."
	cd tui && cargo test --test api_integration -- --test-threads=1

# ============================================================
# Clean Targets
# ============================================================

## Clean all build artifacts
clean: clean-launcher clean-tui clean-webui

clean-launcher:
	@echo "Cleaning launcher..."
	cd launcher && cargo clean

clean-tui:
	@echo "Cleaning TUI..."
	cd tui && cargo clean

clean-webui:
	@echo "Cleaning Web UI..."
	rm -rf webui/build webui/.svelte-kit

# ============================================================
# Install Target
# ============================================================

## Install binaries to ~/.local/bin
install: all
	@echo "Installing binaries to ~/.local/bin..."
	@mkdir -p ~/.local/bin
	cp launcher/target/release/doomsday ~/.local/bin/
	cp tui/target/release/doomsday-tui ~/.local/bin/
	@echo "Installed: doomsday, doomsday-tui"

# ============================================================
# Distribution Targets
# ============================================================

## Show this help message
help:
	@echo "Doomsday OS Build System"
	@echo ""
	@echo "Usage: make [target]"
	@echo ""
	@echo "Build Targets:"
	@echo "  all          Build everything (launcher, tui, webui)"
	@echo "  launcher     Build the Rust launcher (release)"
	@echo "  tui          Build the Rust TUI (release)"
	@echo "  webui        Build the SvelteKit Web UI"
	@echo "  debug        Build all in debug mode"
	@echo ""
	@echo "Development Targets:"
	@echo "  dev          Start development server (serve command)"
	@echo "  dev-full     Start full stack with supervisor"
	@echo ""
	@echo "Test Targets:"
	@echo "  test         Run all tests"
	@echo "  test-python  Run Python tests only"
	@echo "  test-launcher Run launcher tests only"
	@echo "  test-tui     Run TUI tests only"
	@echo ""
	@echo "Other Targets:"
	@echo "  clean        Clean all build artifacts"
	@echo "  install      Install binaries to ~/.local/bin"
	@echo "  help         Show this help message"
