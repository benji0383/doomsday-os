# Doomsday OS

> Build custom, bootable, air-gapped operating systems powered by AI Agents.

## Overview

Doomsday OS is a build system that generates custom, bootable, air-gapped operating systems with integrated AI capabilities. Unlike traditional RAG systems that rely on pre-computed embeddings, Doomsday OS uses an agentic architecture where LLMs autonomously use tools to retrieve and synthesize information.

## Features

- **Agent-First Architecture**: AI Agents with tools are the primary interface
- **Offline-First**: Zero network dependency at runtime; all assets bundled
- **Tool-Based Retrieval**: LLMs use Kiwix tools instead of pre-computed embeddings
- **Portable**: Boots from USB on any x86_64 hardware
- **Multi-Agent**: Specialized agents for different domains (medical, survival, general)
- **Modern Build System**: Uses bootc (bootable containers) for reliable image builds

## Installation

```bash
# Clone the repository
git clone https://github.com/doomsday-os/doomsday-os.git
cd doomsday-os

# Install with uv
uv sync --all-extras

# Install podman (required for building images)
# Fedora/RHEL: sudo dnf install podman
# Ubuntu/Debian: sudo apt install podman
# macOS: brew install podman && podman machine init && podman machine start
```

## Quick Start

```bash
# Run the CLI
doomsday --help

# Initialize a new project
doomsday init

# Download knowledge bases and models
doomsday download

# Build the fat binary (contains Python, Ollama, Kiwix, TUI)
doomsday build-binary

# Build the data pack (contains models and ZIM files)
doomsday build-data

# Build the bootable ISO (uses bootc - modern and reliable!)
doomsday build-bootc
```

## Building a Bootable ISO

Doomsday OS uses **bootc** (bootable containers) to create reliable, modern bootable images:

```bash
# Build all components
doomsday build-binary    # Creates ./dist/doomsday (fat binary)
doomsday build-data      # Creates ./dist/doomsday-data.tar.zst (data pack)

# Build bootable ISO
doomsday build-bootc --binary ./dist/doomsday --data ./dist/doomsday-data.tar.zst

# The ISO will be at ./dist/doomsday.iso
```

### Alternative Output Formats

The `build-bootc` command supports multiple output formats:

```bash
# ISO (default) - for USB/CD boot
doomsday build-bootc --type iso --output ./dist/doomsday.iso

# QCOW2 - for QEMU/KVM VMs
doomsday build-bootc --type qcow2 --output ./dist/doomsday.qcow2

# VMDK - for VMware
doomsday build-bootc --type vmdk --output ./dist/doomsday.vmdk

# Raw disk image
doomsday build-bootc --type raw --output ./dist/doomsday.raw
```

## Architecture

```
USER ──► AGENT ──► TOOLS ──► KNOWLEDGE
          │                      │
          │    ┌─────────────────┘
          │    │
          ▼    ▼
  ┌─────────────────────────────────────────────┐
  │              AGENT RUNTIME                   │
  │  ┌─────────┐  ┌─────────┐  ┌─────────┐     │
  │  │ Medical │  │ General │  │Survival │     │
  │  │  Agent  │  │  Agent  │  │  Agent  │     │
  │  └────┬────┘  └────┬────┘  └────┬────┘     │
  │       │            │            │           │
  │       └────────────┼────────────┘           │
  │                    ▼                        │
  │  ┌───────────────────────────────────────┐ │
  │  │            TOOL LIBRARY                │ │
  │  │  kiwix_search │ kiwix_read │ calc │...│ │
  │  └───────────────────────────────────────┘ │
  └─────────────────────────────────────────────┘
```

## Development

```bash
# Install dev dependencies
uv sync --all-extras

# Run tests
uv run pytest

# Run linter
uv run ruff check .

# Run type checker
uv run mypy src/
```

## License

MIT License - See [LICENSE](LICENSE) for details.
