# Doomsday OS Website — Technical Specification

## Overview
A clean, professional marketing and documentation website for Doomsday OS — a build system for creating custom, portable, air-gapped AI assistants powered by local LLMs and offline knowledge bases.

## Design Principles

### Visual Style
- **Theme**: Dark mode first (space/dark theme)
- **Colors**: Deep space black, accent blue/cyan, white text
- **Typography**: Clean, readable fonts (Inter or similar)
- **Layout**: Responsive grid system, mobile-first design
- **Whitespace**: Generous padding for readability

### Content Structure
- Hero section with value proposition
- Feature showcase with screenshots carousel
- Three deployment options explained
- Technical architecture overview
- Tutorial/getting started guide
- Download section (placeholder for ISO downloads)
- Documentation links
- FAQ/Support section

## Pages & Sections

### 1. Homepage

#### Hero Section
- Doomsday OS logo (from resources/doomsdayos-logo.png)
- Tagline: "AI Agents for the End of the World"
- Three deployment option badges: 2-files | Live USB | Installer ISO
- CTA buttons: "Get Started" | "View Demo"
- Animated background (subtle particles or stars)

#### Key Value Propositions
**Visual: Three-column cards**

| Option | Description | Use Case |
|--------|-------------|----------|
| **Two Files** | `doomsday` + `data.tar` copied anywhere | Any Linux system, no installation |
| **Live USB** | Bootable raw disk image | Boot any computer directly |
| **Installer ISO** | Offline Fedora installer | Permanent installation to disk |

#### Screenshot Carousel/Slider
- TUI screenshots (3-4 images)
- Web UI screenshots (3-4 images)
- Live USB/QEMU screenshots (2-3 images)
- Auto-play with navigation dots
- Keyboard navigation support
- Responsive image loading

#### Why Doomsday OS?
- **No installation** — Copy files or boot from USB
- **No dependencies** — Python, Ollama, Kiwix all bundled
- **No configuration** — Works out of the box
- **No internet** — 100% air-gapped operation
- **Any hardware** — Boot from USB on any x86_64 machine
- **AI-powered** — Intelligent assistant that can reason, search, and synthesize

### 2. Features Page

#### AI-Powered Agents
- Local LLM inference via Ollama
- Specialized agents: Medical, General Knowledge, Survival
- Tool-augmented reasoning with citations

#### Offline Knowledge Bases
- Wikipedia (full or medical subset)
- WikiHow step-by-step guides
- StackExchange Q&A (Outdoors, DIY, Gardening)
- Powered by Kiwix ZIM format

#### Simple Architecture
- Single self-extracting binary
- Separate data pack for easy updates
- Bootable live USB for any hardware
- Offline installer ISO for permanent installations
- No systemd, no containers, no complexity

#### Multiple Interfaces
- **TUI** — Beautiful terminal interface
- **Web UI** — Modern browser-based chat
- **API** — RESTful API for integration

### 3. Architecture Page

#### Visual Diagrams
- High-level system architecture (3 deployment modes)
- Fat binary architecture breakdown
- Component communication flow
- Data pack format

#### Technical Details
- Python 3.13 runtime (python-build-standalone)
- Ollama server for LLM inference
- Kiwix-serve for offline knowledge access
- Rust TUI and SvelteKit Web UI
- FastAPI agent runtime

### 4. Tutorial/Quick Start

#### Step-by-step Guide
1. **Prerequisites** — Linux, Python 3.12+, 8GB RAM
2. **Install Prerequisites** — uv, Rust, Node.js
3. **Clone & Install** — git clone, uv sync
4. **Initialize Config** — doomsday init wizard
5. **Browse Catalog** — Choose models and ZIM files
6. **Download Assets** — doomsday download
7. **Build Components** — doomsday download-components
8. **Build Data Pack** — doomsday build-data
9. **Build Binary** — doomsday build-binary
10. **Run** — ./doomsday serve

#### Interactive Code Snippets
- Bash commands with copy button
- Expected output displays
- Success indicators

### 5. Downloads Page

**Status: COMING SOON**

#### Placeholder Content
```
# Downloads — Coming Soon

We're currently building our download infrastructure. 

## Available Artifacts

| Artifact | Status | Description |
|----------|--------|-------------|
| Two Files (doomsday + data.tar) | 🟡 Coming Soon | Portable binary + data pack |
| Live USB Images | 🟡 Coming Soon | Bootable disk images |
| Installer ISO | 🟡 Coming Soon | Offline installer |

## What's Coming

- Pre-built downloads for common configurations
- Automatic version detection
- Checksums for verification
- Direct download links

## Build Your Own

For now, you can build Doomsday OS yourself:

```bash
git clone https://github.com/cartesia-one/doomsday-os.git
cd doomsday-os
uv sync
uv run doomsday --help
```

See our [Tutorial](/tutorial) for detailed instructions.
```

### 6. Documentation Page

#### Navigation
- **Getting Started**:
  - Quick Start
  - Configuration Guide
  - Command Reference
  
- **Deployment Options**:
  - Two Files Method
  - Building Live USB
  - Building Installer ISO
  - Installing on Existing System
  
- **Advanced**:
  - Custom Agents
  - Tool System
  - Architecture Overview
  
- **Reference**:
  - API Documentation
  - File Formats
  - Configuration Options

### 7. FAQ/Support

#### Common Questions

**What is Doomsday OS?**
A build system for creating custom, portable, air-gapped AI assistants.

**Does it require internet?**
No. Everything works completely offline once built.

**How much storage do I need?**
2-5 GB for the binary, plus 2-100 GB for data packs depending on configuration.

**What hardware does it run on?**
x86_64 Linux systems. Live USB works on any compatible hardware.

**Can I customize it?**
Yes. Choose your LLM models, knowledge bases, and even create custom agents.

**Is it free?**
Yes. Licensed under GPL-3.0.

#### Support Channels
- GitHub Issues
- Documentation
- Community Forum (if applicable)

### 8. Footer

#### Links
- GitHub Repository
- Documentation
- License (GPL-3.0)
- Acknowledgments

#### Social/Meta
- Version: 1.0.0
- Last Updated: February 2026

## Technical Implementation

### Tech Stack (Recommended)
- **Framework**: SvelteKit (static export)
- **Styling**: Tailwind CSS or CSS modules
- **Deployment**: GitHub Pages or Netlify
- **Search**: Algolia or local search library

### File Structure
```
website/
├── src/
│   ├── routes/
│   │   ├── +page.svelte          (Homepage)
│   │   ├── routes/
│   │   │   ├── features/+page.svelte
│   │   │   ├── architecture/+page.svelte
│   │   │   ├── tutorial/+page.svelte
│   │   │   ├── downloads/+page.svelte
│   │   │   ├── docs/+page.svelte
│   │   │   └── faq/+page.svelte
│   │   ├── +error.svelte
│   │   └── +layout.svelte
│   ├── lib/
│   │   ├── components/
│   │   │   ├── Carousel.svelte
│   │   │   ├── FeatureCard.svelte
│   │   │   ├── CodeBlock.svelte
│   │   │   └── ...
│   │   └── utils.js
│   └── app.css
├── static/
│   ├── images/
│   │   ├── hero-bg.jpg
│   │   ├── screenshots/
│   │   │   ├── tui-1.png
│   │   │   ├── tui-2.png
│   │   │   ├── tui-3.png
│   │   │   ├── web-1.png
│   │   │   ├── web-2.png
│   │   │   ├── web-3.png
│   │   │   ├── qemu-1.png
│   │   │   └── qemu-2.png
│   │   └── logo.svg
│   └── favicon.ico
├── package.json
├── svelte.config.js
└── tailwind.config.js (if using Tailwind)
```

### Key Components

#### Carousel Component
- Auto-slide with configurable interval
- Navigation arrows
- Dots for current slide
- Keyboard navigation
- Touch swipe support for mobile

#### Screenshot Gallery
- Lightbox modal on click
- Caption/description
- Responsive grid layout

#### Code Block Component
- Syntax highlighting
- Copy button
- Line numbers (optional)
- Bash/terminal styling

## Brand Assets

### Colors
- **Background**: #0a0a0f (deep space black)
- **Background Alt**: #121218 (dark grey)
- **Primary**: #3b82f6 (blue)
- **Primary Dark**: #2563eb
- **Accent**: #06b6d4 (cyan)
- **Text Main**: #ffffff
- **Text Muted**: #9ca3af
- **Border**: #1f2937

### Fonts
- **Headings**: Inter Bold/semibold
- **Body**: Inter Regular
- **Code**: JetBrains Mono/Roboto Mono

### Logo Usage
- Full logo on homepage hero
- Icon version for favicon
- White logo on dark backgrounds
- Dark logo on light backgrounds (if needed)

## SEO & Performance

### Meta Tags
- Title: "Doomsday OS — AI Agents for the End of the World"
- Description: Build custom, portable, air-gapped AI assistants powered by local LLMs and offline knowledge bases.
- Open Graph tags for social sharing
- Twitter Card metadata

### Performance
- lazy-loaded images
- optimized PNG/WebP formats
- minimal JavaScript
- static export compatible
- fast load times (< 2s on 3G)

### Accessibility
- High contrast mode
- Keyboard navigation
- ARIA labels
- Semantic HTML
- Screen reader friendly

## Analytics & Tracking

### Goals
- Track visitor interest in different sections
- Monitor download page visits (when live)
- Understand user journey through tutorial

### Implementation
- Plausible Analytics (privacy-focused) or Google Analytics
- Event tracking for button clicks
- Form submissions (newsletter if added)

## Future Enhancements

###_phase 2 Features
- Blog/News section
- Community showcase
- Download history/analytics
- Version changelog
- Community forum integration
- Newsletter signup
- Dark/Light mode toggle
- Multi-language support

## Content Sources

### From README.md
- All educational content
- Use cases and scenarios
- Feature descriptions
- Technical specifications (simplified)

### From SPECS.md
- Architecture diagrams
- Technical details
- Component specifications
- File format descriptions (simplified)

## Notes

- Screenshots from `resources/screenshots/` should be used
- Logo from `resources/doomsdayos-logo.png`
- Keep technical details accurate but accessible to non-technical users
- Emphasize the "off-grid" and "emergency preparedness" angles
- Highlight the ease of use despite sophisticated technology
- Make the three deployment options crystal clear
