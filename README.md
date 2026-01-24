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

## Installation

```bash
# Clone the repository
git clone https://github.com/doomsday-os/doomsday-os.git
cd doomsday-os

# Install with uv
uv sync --all-extras
```

## Quick Start

```bash
# Run the CLI
doomsday --help

# Initialize a new project
doomsday init

# Download knowledge bases
doomsday download

# Build the image
doomsday build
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
