<p align="center">
  <img src="resources/doomsdayos-logo.png" alt="Doomsday OS Logo" width="200"/>
</p>

<h1 align="center">Doomsday OS</h1>

<p align="center">
  <strong>AI Agents for the End of the World.</strong>
</p>

<p align="center">
  <a href="#-what-is-doomsday-os">What is it?</a> •
  <a href="#-why-doomsday-os">Why?</a> •
  <a href="#-features">Features</a> •
  <a href="#-quick-start">Quick Start</a> •
  <a href="#-build-a-live-usb">Live USB</a> •
  <a href="#️-install-on-an-existing-system">Install</a> •
  <a href="#-build-an-offline-installer-iso">Installer ISO</a> •
  <a href="#-tutorial">Tutorial</a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/version-1.0.0-blue.svg" alt="Version"/>
  <img src="https://img.shields.io/badge/license-GPL--3.0-green.svg" alt="License"/>
  <img src="https://img.shields.io/badge/python-3.12+-yellow.svg" alt="Python"/>
  <img src="https://img.shields.io/badge/platform-Linux-lightgrey.svg" alt="Platform"/>
</p>

---

## 🌍 What is Doomsday OS?

**Doomsday OS** is a build system for creating **custom, portable, air-gapped AI assistants** powered by local LLMs and offline knowledge bases.

It produces **three deployment options**:

| Artifact | Description | Use Case |
|----------|-------------|----------|
| `doomsday` + `doomsday-data.tar` | Two portable files you can copy anywhere | Run on any existing Linux system |
| **Live USB Image** | Bootable raw disk image | Boot any computer directly into Doomsday OS (no installation) |
| **Installer ISO** | Offline Fedora installer with Doomsday | Install permanently to disk with full OS (no internet required) |

### Option 1: Two Files, Any Linux System

Copy the fat binary and data pack to **any Linux system**—no installation, no dependencies, no internet required. Just run `./doomsday serve` and you have a fully functional AI assistant.

### Option 2: Bootable Live USB

Build a **complete bootable operating system** that runs entirely from a USB stick. Plug it into any x86_64 computer, boot from USB, and you're immediately running Doomsday OS with full AI capabilities. No hard drive installation required—the entire system runs from the USB stick.

### Option 3: Offline Installer ISO

Build a **custom Fedora installer** that includes all Doomsday components. Boot from USB, run the installer completely offline, and get a permanent Doomsday OS installation on the target machine's hard drive. Perfect for dedicated appliances or systems that need to survive USB removal.

## 📸 Screenshots

### TUI & Web UI

| TUI | Web UI |
|-----|--------|
| ![TUI Screenshot 1](resources/screenshots/tui-1.png) | ![Web UI Screenshot 1](resources/screenshots/web-1.png) |
| *TUI: Main chat interface with agent selection* | *Web UI: Modern browser-basedchat interface* |
| ![TUI Screenshot 2](resources/screenshots/tui-2.png) | ![Web UI Screenshot 2](resources/screenshots/web-2.png) |
| *TUI: Tool usage with citations* | *Web UI: Tool usage with citations* |
| ![TUI Screenshot 3](resources/screenshots/tui-3.png) | ![Web UI Screenshot 3](resources/screenshots/web-3.png) |
| *TUI: Generated reply* | *Web UI: Generated reply* |

### Doomsday OS Live on QEMU

| Booting | Running |
|---------|---------|
| ![QEMU Screenshot 1](resources/screenshots/qemu-1.png) | ![QEMU Screenshot 2](resources/screenshots/qemu-2.png) |
| *Booting Doomsday OS in QEMU* | *Doomsday OS running live with TUI* |

---

## 🤔 Why Doomsday OS?

### The Problem

In an increasingly connected world, we've become dependent on cloud services for information. But what happens when:

- 🌊 **Natural disasters** knock out infrastructure
- 🏔️ **Remote locations** have no connectivity  
- 🔒 **Privacy concerns** require offline operation
- ⚡ **Critical situations** demand instant, reliable access

Traditional offline solutions are cumbersome—installing databases, configuring services, managing dependencies. They break, they drift, they're hard to reproduce.

### The Solution

Doomsday OS takes a different approach: **everything portable, from two files to a complete bootable OS**.

- **No installation** — Copy files or boot from USB
- **No dependencies** — Python, Ollama, Kiwix all bundled
- **No configuration** — Works out of the box
- **No internet** — 100% air-gapped operation
- **Any hardware** — Boot from USB on any x86_64 machine
- **AI-powered** — Not just static pages, but an intelligent assistant that can reason, search, and synthesize

### Use Cases

| Scenario | How Doomsday Helps |
|----------|-------------------|
| **Emergency Preparedness** | Medical knowledge, survival guides, how-to instructions offline |
| **Remote Field Work** | Researchers, aid workers, explorers with no connectivity |
| **Education** | Schools in areas with limited internet access |
| **Privacy** | Complete data sovereignty, nothing leaves your device |
| **Archival** | Preserve human knowledge in a portable, accessible format |
| **Disaster Recovery** | Boot any available computer with your knowledge base on USB |
| **Dedicated Appliances** | Install permanently to create offline AI kiosks or stations |

---

## ✨ Features

### 🤖 AI-Powered Agents
- Local LLM inference via Ollama (no cloud, no API keys)
- Specialized agents: Medical, General Knowledge, Survival
- Tool-augmented reasoning with citations

### 📚 Offline Knowledge Bases
- Wikipedia (full or medical subset)
- WikiHow step-by-step guides
- StackExchange Q&A (Outdoors, DIY, Gardening)
- Powered by Kiwix ZIM format

### 🎯 Simple Architecture
- Single self-extracting binary
- Separate data pack for easy updates
- **Bootable live USB** for any hardware
- **Offline installer ISO** for permanent installations
- No systemd, no containers, no complexity

### 🖥️ Multiple Interfaces
- **TUI** — Beautiful terminal interface
- **Web UI** — Modern browser-based chat
- **API** — RESTful API for integration

### 🔧 Customizable
- Choose your LLM (Qwen, Llama, Gemma, Phi, etc.)
- Select knowledge bases for your use case
- Create custom agents with specialized prompts

---

## 🏗️ Architecture Overview

Doomsday OS is designed around a modular, portable architecture that can deploy in three different modes depending on your needs. Whether you need a simple portable app, a bootable USB, or a full permanent installation, the same core components power all deployment options.

```
┌──────────────────────────────────────────────────────────────────────────────────┐
│                                  DOOMSDAY OS                                     │
├──────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│             TWO FILES            LIVE USB             INSTALLER ISO              │
│             ═════════            ════════             ══════════════             │
│                                                                                  │
│          ┌──────────────┐     ┌──────────────┐       ┌──────────────┐            │
│          │  doomsday    │     │  Live USB    │       │  Installer   │            │
│          │  + data.tar  │     │   Image      │       │     ISO      │            │
│          └──────┬───────┘     └──────┬───────┘       └──────┬───────┘            │
│                 │                    │                      │                    │
│                 ▼                    ▼                      ▼                    │
│          ┌──────────────┐     ┌──────────────┐       ┌──────────────┐            │
│          │ Any Linux    │     │ Boot from    │       │ Install to   │            │
│          │ (copy & run) │     │ USB (no HDD) │       │ disk offline │            │
│          └──────────────┘     └──────────────┘       └──────────────┘            │
│                                                                                  │
└──────────────────────────────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────────────────────────┐
│                                                                                  │
│   ┌──────────────────────────────────────────────────────────────────────────┐   │
│   │                 FAT BINARY ARCHITECTURE (doomsday)                       │   │
│   │                                                                          │   │
│   │  ┌────────────┐  ┌────────────┐  ┌────────────┐  ┌────────────┐          │   │
│   │  │   Python   │  │   Ollama   │  │   Kiwix    │  │  TUI/WebUI │          │   │
│   │  │   Runtime  │  │   Server   │  │   Server   │  │ Interfaces │          │   │
│   │  └─────┬──────┘  └─────┬──────┘  └──────┬─────┘  └─────┬──────┘          │   │
│   │        │               │                │              │                 │   │
│   │        └───────────────┴────────────────┴──────────────┘                 │   │
│   │                                 │                                        │   │
│   │                                 ▼                                        │   │
│   │                   ┌────────────────────────────┐                         │   │
│   │                   │    AI Agent Runtime API    │                         │   │
│   │                   └────────────────────────────┘                         │   │
│   └──────────────────────────────────────────────────────────────────────────┘   │
│                                                                                  │
│   ┌──────────────────────────────────────────────────────────────────────────┐   │
│   │                   DATA PACK (doomsday-data.tar)                          │   │
│   │              models/*.gguf  │  zim/*.zim  │  config/                     │   │
│   └──────────────────────────────────────────────────────────────────────────┘   │
│                                                                                  │
└──────────────────────────────────────────────────────────────────────────────────┘
```

---

## 🚀 Quick Start

### Prerequisites

- **Linux** (x86_64)
- **Python 3.12+** with [uv](https://docs.astral.sh/uv/)
- **8 GB RAM** recommended (4 GB minimum)
- **Rust toolchain** (for building TUI/Launcher)
- **Node.js 18+** (for building Web UI)

### Install Prerequisites

**uv (Python package manager):**
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

**Rust (Cargo toolchain):**
```bash
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh
```

**Node.js (via nvm):**
```bash
curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/v0.40.4/install.sh | bash
nvm install node
```

### Installation

```bash
# Clone the repository
git clone https://github.com/cartesia-one/doomsday-os.git
cd doomsday-os

# Install Python dependencies
uv sync
```

---

## 📖 Tutorial: Building Your First Doomsday Distro

This step-by-step guide will walk you through creating a complete, portable Doomsday OS distribution.

### Step 1: Create a Build Directory

Create a dedicated directory for your build artifacts:

```bash
mkdir build
cd build/
```

### Step 2: Explore the CLI

Run the main command to see available options:

```bash
uv run doomsday
```

```
 Usage: doomsday [OPTIONS] COMMAND [ARGS]...

 Build custom, bootable, air-gapped operating systems powered by AI Agents.

╭─ Options ──────────────────────────────────────────────────────────────────╮
│ --version             -v        Show version and exit.                     │
│ --help                          Show this message and exit.                │
╰────────────────────────────────────────────────────────────────────────────╯
╭─ Commands ─────────────────────────────────────────────────────────────────╮
│ init                 Initialize a new Doomsday OS configuration.           │
│ download             Download ZIM files and LLM models.                    │
│ download-components  Download binary components for the fat binary build.  │
│ serve                Start the agent runtime server (development mode).    │
│ tui                  Launch the TUI chat interface.                        │
│ build-data           Build a data pack archive.                            │
│ build-all            Build both fat binary and data pack.                  │
│ build-binary         Build the Doomsday fat binary.                        │
│ run                  Run Doomsday with all services (Ollama, Kiwix, API).  │
│ catalog              Browse available ZIM files and LLM models.            │
╰────────────────────────────────────────────────────────────────────────────╯
```

### Step 3: Browse the Catalog

Before configuring your build, explore what's available. Check the available knowledge bases:

```bash
uv run doomsday catalog zim
```

```
                                 Available ZIM Files
┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━┓
┃ ID                         ┃ Name                           ┃   Size ┃ Recommended For       ┃
┡━━━━━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━┩
│ wikipedia_en_medicine_maxi │ Wikipedia Medicine (Maxi)      │ 2.0 GB │ medical, survival     │
│ wikipedia_en_medicine_mini │ Wikipedia Medicine (Mini)      │ 164 MB │ medical, low-storage  │
│ wikipedia_en_all_nopic     │ Wikipedia English (No Pictures)│  48 GB │ general, survival     │
│ wikihow_en_all_maxi        │ WikiHow (Full)                 │  10 GB │ survival, general     │
│ stackexchange_outdoors     │ StackExchange Outdoors         │ 143 MB │ survival              │
│ stackexchange_diy          │ StackExchange DIY              │ 1.9 GB │ survival, general     │
│ stackexchange_gardening    │ StackExchange Gardening        │ 922 MB │ survival, agriculture │
└────────────────────────────┴────────────────────────────────┴────────┴───────────────────────┘

  Total size: 64 GB
```

Check the available LLM models:

```bash
uv run doomsday catalog models
```

```
                                   Available LLM Models
┏━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━┳━━━━━━━━━┳━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━┓
┃ ID               ┃ Name                    ┃   Size ┃ Min RAM ┃ Tools ┃ Description         ┃
┡━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━╇━━━━━━━━━╇━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━┩
│ qwen3:0.6b       │ Qwen 3 0.6B             │ 512 MB │ 🟢 1 GB │  ✅   │ Minimal version     │
│ qwen3:1.7b       │ Qwen 3 1.7B             │ 1.4 GB │ 🟢 2 GB │  ✅   │ Ultra-lightweight   │
│ gemma2:2b        │ Gemma 2 2B              │ 1.6 GB │ 🟢 2 GB │  ✅   │ Google's model      │
│ qwen3:4b         │ Qwen 3 4B (Instruct)    │ 2.5 GB │ 🟢 4 GB │  ✅   │ Flagship small      │
│ nemotron-mini:4b │ NVIDIA Nemotron Mini 4B │ 2.7 GB │ 🟢 4 GB │  ✅   │ NVIDIA specialized  │
│ phi4-mini        │ Phi-4 Mini (3.8B)       │ 2.4 GB │ 🟢 4 GB │  ✅   │ Microsoft reasoning │
│ llama3.2:3b      │ Llama 3.2 3B            │ 2.0 GB │ 🟢 4 GB │  ✅   │ Meta's edge model   │
│ ministral-3:3b   │ Ministral 3B            │ 1.9 GB │ 🟢 4 GB │  ✅   │ Mistral edge-first  │
└──────────────────┴─────────────────────────┴────────┴─────────┴───────┴─────────────────────┘
```

### Step 4: Initialize Configuration

Run the interactive wizard to create your configuration:

```bash
uv run doomsday init
```

The wizard guides you through:

1. **Hardware Specifications** — Tell it about your target system's RAM and storage
2. **Model Selection** — Choose which LLM(s) to include based on your hardware
3. **Knowledge Bases** — Select which ZIM files to include

```
╭─────────────────────── 🌑 Doomsday OS ───────────────────────╮
│ Welcome to Doomsday OS Configuration Wizard                  │
│                                                              │
│ This wizard will help you create a configuration file for    │
│ building your custom, offline, AI-powered operating system.  │
╰──────────────────────────────────────────────────────────────╯

How much RAM does your target system have?
  RAM (GB): 8

How much storage space can you allocate?
  Storage (GB): 32

✓ Hardware: 8 GB RAM, 32 GB storage

Select models (1): 2
✓ Selected: Qwen 3 1.7B (1.4 GB)

Select knowledge bases: 1,2
✓ Selected: StackExchange Outdoors, Wikipedia Medicine (Mini)

Save configuration to doomsday.toml? [y/n]: y
✓ Configuration saved!
```

This creates a `doomsday.toml` file with your configuration.

### Step 5: Download Assets

Download the LLM models and ZIM files specified in your configuration:

```bash
uv run doomsday download
```

```
╭────────────────────────── LLM Models ──────────────────────────╮
│ Downloading 1 LLM model(s)                                     │
│   • Qwen 3 1.7B (qwen3:1.7b)                                   │
╰────────────────────────────────────────────────────────────────╯

╭────────────────────── Doomsday Download ───────────────────────╮
│ Downloading 2 file(s)                                          │
│ Output directory: ~/.cache/doomsday/data                       │
╰────────────────────────────────────────────────────────────────╯

StackExchange Outdoors    ━━━━━━━━━━━━━━━━━━━━━━ 100% • 150.3 MB
Wikipedia Medicine (Mini) ━━━━━━━━━━━━━━━━━━━━━━ 100% • 171.8 MB

                Download Summary
┏━━━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━┳━━━━━━━━━━━━━━┓
┃ File                      ┃     Size ┃    Status    ┃
┡━━━━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━╇━━━━━━━━━━━━━━┩
│ StackExchange Outdoors    │ 143.4 MB │ ✅ Completed │
│ Wikipedia Medicine (Mini) │ 163.8 MB │ ✅ Completed │
└───────────────────────────┴──────────┴──────────────┘
```

### Step 6: Download Binary Components

Download the runtime components (Python, Ollama, Kiwix) needed for the fat binary:

```bash
uv run doomsday download-components
```

```
╭─────────────────── Component Download ───────────────────────╮
│ Downloading Binary Components                                │
│                                                              │
│ Platform: linux-x86_64                                       │
│ Cache: ~/.cache/doomsday/downloads                           │
╰──────────────────────────────────────────────────────────────╯

                   Download Plan
┏━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━┳━━━━━━━━━┳━━━━━━━━━┓
┃ Component         ┃ Version ┃    Size ┃ Status  ┃
┡━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━╇━━━━━━━━━╇━━━━━━━━━┩
│ Python Standalone │ 3.13.11 │   65 MB │ ✓ Ready │
│ Ollama            │ 0.15.1  │ 1700 MB │ ✓ Ready │
│ Kiwix Tools       │ 3.8.1   │   21 MB │ ✓ Ready │
└───────────────────┴─────────┴─────────┴─────────┘
```

### Step 7: Build the Data Pack

Package your models and knowledge bases into a portable data archive:

```bash
uv run doomsday build-data
```

```
╭────────────────────── Doomsday Data Pack ──────────────────────╮
│ Building Data Pack                                             │
│                                                                │
│ Configuration: doomsday.toml                                   │
│ Output: ./dist/doomsday-data.tar                               │
│                                                                │
│ Content:                                                       │
│   Models: 1 (qwen3:1.7b)                                       │
│   ZIM files: 2 (stackexchange_outdoors, wikipedia_medicine)    │
╰────────────────────────────────────────────────────────────────╯

╭────────────────────── Build Complete ──────────────────────────╮
│ ✓ Data pack created successfully!                              │
│                                                                │
│ Output: dist/doomsday-data.tar                                 │
│ Size: 1586.9 MB                                                │
╰────────────────────────────────────────────────────────────────╯
```

### Step 8: Build the Fat Binary

Create the self-contained executable with all runtime components:

```bash
uv run doomsday build-binary
```

```
╭──────────────────── Doomsday Build Binary ─────────────────────╮
│ Building Fat Binary                                            │
│                                                                │
│ Output: ./dist/doomsday                                        │
│ Version: 0.1.0                                                 │
╰────────────────────────────────────────────────────────────────╯

┏━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Component           ┃ Status  ┃ Path/Source                   ┃
┡━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ Python Dir          │ ✓ found │ ~/.cache/doomsday/.../python  │
│ Ollama Binary       │ ✓ found │ ~/.cache/doomsday/.../ollama  │
│ Kiwix Serve Binary  │ ✓ found │ ~/.cache/doomsday/.../kiwix   │
│ Tui Binary          │ ✓ found │ tui/target/release/...        │
│ Webui Dir           │ ✓ found │ webui/build                   │
│ Launcher Binary     │ ✓ found │ launcher/target/release/...   │
└─────────────────────┴─────────┴───────────────────────────────┘

╭────────────────────── Build Complete ──────────────────────────╮
│ ✓ Fat binary created successfully!                             │
│                                                                │
│ Output: dist/doomsday                                          │
│ Size: 4912.6 MB                                                │
╰────────────────────────────────────────────────────────────────╯
```

### Step 9: Run Your Distribution

Your build is complete! In the `dist/` folder you now have:

```bash
ls dist/
```
```
doomsday            # The fat binary (all runtime components)
doomsday-data.tar   # The data pack (models + knowledge bases)
```

**Copy these two files to any Linux system** and run:

```bash
# Start all services (API server, Ollama, Kiwix)
./doomsday serve
```

```
╭──────────────────────── doomsday run ──────────────────────────╮
│ 🌑 Starting Doomsday                                           │
│                                                                │
│ Data directory: ~/.cache/doomsday/0.1.0/data                   │
│ API port: 8000                                                 │
│ Mode: headless                                                 │
│                                                                │
│ Press Ctrl+C to stop                                           │
╰────────────────────────────────────────────────────────────────╯

16:54:19 [supervisor] Starting Doomsday supervisor
16:54:19 [     kiwix] The Kiwix server is running at http://127.0.0.1:8080
16:54:19 [    ollama] Listening on 127.0.0.1:11434 (version 0.15.1)
16:54:20 [       api] Runtime initialized with model: qwen3:1.7b
16:54:20 [supervisor] API server running at http://127.0.0.1:8000
16:54:20 [supervisor] Doomsday supervisor started successfully
```

### Step 10: Access the Interfaces

With the server running, you can interact with Doomsday via:

**Terminal UI:**
```bash
./doomsday tui
```

**Web Interface:**

Open your browser to: **http://localhost:8000**

**API:**
```bash
curl http://localhost:8000/api/health
```

---

## 💾 Build a Live USB

Transform your Doomsday distribution into a **bootable live USB** that runs on any x86_64 computer—no installation required.

### Prerequisites

- **Podman** (container runtime)
- A completed Doomsday build (see tutorial above)
- **16+ GB USB drive** (size depends on your data pack)

### Build the Raw Disk Image

After building your `doomsday` binary and `doomsday-data.tar`, run:

```bash
# Navigate to the iso/live directory
cd iso/live/

# Build the raw disk image
python build-iso.py --dist /path/to/your/dist/folder
```

The script will:

1. **Set up a build environment** — Copies your doomsday binary and data pack
2. **Build a Fedora-based container image** — Creates a bootc container with all components
3. **Generate a raw disk image** — Uses `bootc-image-builder` to create a bootable `.raw` file

```
╭────────────────────── Building RAW Disk Image ─────────────────────────╮
│ Setting up build directory: iso/live/build                             │
│ Generating Containerfile...                                            │
│ Building container image: localhost/doomsday-os:latest                 │
│                                                                        │
│ === Building RAW disk image ===                                        │
│ Running bootc-image-builder...                                         │
│                                                                        │
│ ✓ RAW disk image created successfully!                                 │
│   Location: iso/live/output/image/disk.raw                             │
╰────────────────────────────────────────────────────────────────────────╯
```

### Options

```bash
python build-iso.py --help
```

| Option | Default | Description |
|--------|---------|-------------|
| `--dist` | (required) | Path to folder containing `doomsday` binary and data pack |
| `--output`, `-o` | `./output` | Output directory for the raw image |
| `--tag`, `-t` | `localhost/doomsday-os:latest` | Container image tag |
| `--type` | `tui` | Image type: `tui` (terminal interface only) |

### Write to USB

Once the image is built, write it to a USB drive:

```bash
# Find your USB device (BE CAREFUL - this will erase the drive!)
lsblk

# Write the image (replace sdX with your USB device)
sudo dd if=iso/live/output/image/disk.raw of=/dev/sdX bs=4M status=progress conv=fsync
```

⚠️ **Warning**: Double-check the device name! `dd` will overwrite everything on the target device.

### Boot from USB

1. Insert the USB drive into any x86_64 computer
2. Enter the BIOS/UEFI boot menu (usually F12, F2, Del, or Esc during startup)
3. Select the USB drive as the boot device
4. The system boots directly into Doomsday OS with:
   - **Auto-login** to the `doomsday` user
   - **Automatic startup** of the TUI interface
   - **Full AI capabilities** running from the USB

### What's Included in the Live Image

The live USB image is based on **Fedora 43 bootc** and includes:

- The Doomsday fat binary (`/usr/local/bin/doomsday`)
- Your data pack with models and knowledge bases (`/opt/doomsday/`)
- Auto-login configuration for immediate use
- TUI interface that starts automatically on boot
- No GUI—runs entirely in the terminal for maximum compatibility

---

## 🖥️ Install on an Existing System

If you already have a Linux system running and want to add Doomsday OS to it, you can use the **install script**. This is perfect for:

- Adding Doomsday to an existing server or workstation
- Converting a spare computer into a dedicated Doomsday appliance
- Setting up auto-start so Doomsday launches on boot

### Basic Installation

After building your `doomsday` binary and `doomsday-data.tar`:

```bash
# Install doomsday on your system
sudo ./install/install.sh --dist ./dist
```

This will:
- Install the `doomsday` binary to `/usr/local/bin/`
- Copy the data pack to `/opt/doomsday/`
- Extract the data (models and knowledge bases)
- Create the `doomsday-boot` command

After installation, run:
```bash
doomsday-boot
```

### Transform into a Doomsday Appliance

You can convert any Linux system into a **dedicated Doomsday appliance** that automatically starts Doomsday on boot:

```bash
# Full appliance setup: autologin + auto-startup
sudo ./install/install.sh --dist ./dist --set-auto-login --set-auto-startup
```

This configures:
- **Auto-login** on TTY1 — No login prompt, boots straight to user session
- **Auto-startup** — Doomsday TUI launches immediately on login

On next reboot, the system will automatically boot into Doomsday OS.

### Installation Options

| Option | Description |
|--------|-------------|
| `--dist <path>` | Path to folder with `doomsday` binary and data pack (required) |
| `--prefix <path>` | Where to install binary (default: `/usr/local`) |
| `--data-dir <path>` | Where to store data (default: `/opt/doomsday`) |
| `--user <username>` | User for autologin/startup (default: current user) |
| `--set-auto-login` | Configure autologin on TTY1 |
| `--set-auto-startup` | Launch Doomsday automatically on login |

### Example: Dedicated Appliance for Different User

```bash
# Create a dedicated doomsday user and set up appliance
sudo useradd -m doomsday
sudo ./install/install.sh --dist ./dist \
    --user doomsday \
    --set-auto-login \
    --set-auto-startup
```

---

## 📀 Build an Offline Installer ISO

Create a **custom Fedora installer** that installs Doomsday OS completely offline. Unlike the live USB which runs from the USB stick, the installer ISO **permanently installs** Doomsday to the target computer's hard drive.

### When to Use Installer ISO vs Live USB

| Use Case | Live USB | Installer ISO |
|----------|----------|---------------|
| Try before installing | ✅ | ❌ |
| Run without touching hard drive | ✅ | ❌ |
| Permanent installation | ❌ | ✅ |
| Survives USB removal | ❌ | ✅ |
| Full OS with updates capability | ❌ | ✅ |
| Dedicated appliance/kiosk | ⚠️ Limited | ✅ |

### Prerequisites

- **Fedora/RHEL system** (for lorax/mkksiso tools)
- A **base Fedora ISO** (Server or Workstation)
- Your completed Doomsday build (`doomsday` + `doomsday-data.tar`)

### Build the Installer ISO

```bash
# Install prerequisites (Fedora/RHEL)
sudo dnf install lorax

# Build the custom installer ISO
./iso/install/build-installer.sh \
    --dist ./dist \
    --base /path/to/Fedora-Server-dvd-x86_64-41-1.4.iso
```

This creates `iso/install/output/doomsday-installer.iso`.

### What the Installer Does

1. **Boots into Fedora Anaconda installer** (standard Fedora installer UI)
2. **Runs completely offline** — no network required
3. **Installs Fedora** with automatic partitioning
4. **Runs post-install scripts** that:
   - Install Doomsday binary and data pack
   - Configure autologin on TTY1
   - Set up auto-startup of Doomsday
5. **Creates a ready-to-use system** that boots directly into Doomsday OS

### Write to USB and Install

```bash
# Write the installer ISO to USB
sudo dd if=iso/install/output/doomsday-installer.iso of=/dev/sdX bs=4M status=progress

# Boot target machine from USB and follow installer
```

### Customization

Edit `iso/install/doomsday.ks.template` to customize:
- Disk partitioning scheme
- Additional packages to install
- User credentials
- Network configuration

---

## 🏗️ Project Structure

```
doomsday-os/
├── src/doomsday/          # Python source code
│   ├── agents/            # Agent definitions and runtime
│   ├── tools/             # Tool implementations (Kiwix, calculator)
│   ├── bundle/            # Build system for fat binary and data pack
│   └── cli/               # CLI commands
├── launcher/              # Rust launcher for fat binary
├── tui/                   # Rust TUI application
├── webui/                 # SvelteKit web interface
├── install/               # Installation scripts for existing systems
│   └── install.sh         # Main installer (supports appliance mode)
├── iso/                   # Bootable image builders
│   ├── live/              # Live USB image builder (bootc-based)
│   │   └── build-iso.py   # Build script for live images
│   └── install/           # Offline installer ISO builder
│       └── build-installer.sh  # Build script for installer ISO
├── boot-script/           # Boot scripts for live/installed systems
├── data/                  # Catalog definitions
└── tests/                 # Test suite
```

---

## 🤝 Contributing

We welcome contributions! Here's how you can help:

1. **Report bugs** — Open an issue with reproduction steps
2. **Suggest features** — Share your ideas for improvement
3. **Submit PRs** — Fix bugs or implement new features
4. **Improve docs** — Help make the documentation clearer
5. **Add knowledge** — Suggest new ZIM files or models to support

### Development Setup

```bash
# Clone and install dependencies
git clone https://github.com/cartesia-one/doomsday-os.git
cd doomsday-os
uv sync

# Run tests
uv run pytest

# Run in development mode
uv run doomsday serve
```

---

## 📄 License

Doomsday OS is licensed under the **GNU General Public License v3.0** (GPL-3.0).

This means you are free to:
- ✅ Use the software for any purpose
- ✅ Study and modify the source code
- ✅ Distribute copies
- ✅ Distribute your modifications

Under the condition that:
- 📋 Derivative works must also be licensed under GPL-3.0
- 📋 You must include the original copyright and license notices

See [LICENSE](LICENSE) for the full text.

---

## 🙏 Acknowledgments

Doomsday OS builds on the shoulders of giants:

- [Ollama](https://ollama.com/) — Local LLM inference
- [Kiwix](https://www.kiwix.org/) — Offline Wikipedia and more
- [python-build-standalone](https://github.com/astral-sh/python-build-standalone) — Portable Python
- [ratatui](https://ratatui.rs/) — Terminal UI framework
- [SvelteKit](https://kit.svelte.dev/) — Web UI framework
- The incredible teams behind Qwen, Llama, Gemma, Phi, and other open models

