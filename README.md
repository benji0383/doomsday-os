# Doomsday OS

> Build custom, air-gapped AI knowledge systems powered by AI Agents.

## Overview

Doomsday OS is a build system that generates a self-contained AI knowledge system. Unlike traditional RAG systems that rely on pre-computed embeddings, Doomsday OS uses an agentic architecture where LLMs autonomously use tools to retrieve and synthesize information from offline knowledge bases.

## Features

- **Agent-First Architecture**: AI Agents with tools are the primary interface
- **Offline-First**: Zero network dependency at runtime; all assets bundled
- **Tool-Based Retrieval**: LLMs use Kiwix tools instead of pre-computed embeddings
- **Fat Binary**: Single executable containing all runtime components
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

# Download knowledge bases and models
doomsday download

# Build the fat binary (contains Python, Ollama, Kiwix, TUI)
doomsday build-binary

# Build the data pack (contains models and ZIM files)
doomsday build-data

# Run the system
./doomsday --data ./doomsday-data
```

## Architecture

Doomsday OS produces **two artifacts**:

1. **Fat Binary** (`doomsday`): A self-contained executable with all runtime code (~150-200 MB)
2. **Data Pack** (`doomsday-data.tar.zst`): Compressed archive with models and ZIM files (2-100 GB)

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
