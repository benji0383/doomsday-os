"""
Systemd service file generators for Doomsday OS.

This module generates the systemd unit files for all Doomsday OS services:
- ollama.service - LLM inference server
- kiwix.service - ZIM knowledge server  
- agent-runtime.service - Agent API server
- doomsday-tui.service - Terminal UI (optional)
- doomsday-gui.service - Web UI (optional)
"""


def generate_ollama_service() -> str:
    """
    Generate the Ollama systemd service file.
    
    Ollama runs on port 11434 and serves LLM inference requests.
    It must start before the agent runtime.
    """
    return """\
[Unit]
Description=Ollama LLM Service
Documentation=https://ollama.ai
After=network.target local-fs.target
Wants=network.target

[Service]
Type=simple
User=ollama
Group=ollama
ExecStart=/usr/local/bin/ollama serve
Environment="OLLAMA_HOST=0.0.0.0:11434"
Environment="OLLAMA_MODELS=/data/models"
Environment="OLLAMA_NUM_PARALLEL=1"
Environment="OLLAMA_MAX_LOADED_MODELS=1"
Environment="HOME=/var/lib/ollama"
Restart=always
RestartSec=5
TimeoutStartSec=30

# Resource limits
LimitNOFILE=65536
MemoryMax=80%

# Security hardening
NoNewPrivileges=yes
PrivateTmp=yes
ProtectSystem=strict
ProtectHome=yes
ReadWritePaths=/data/models /var/lib/ollama

[Install]
WantedBy=multi-user.target
"""


def generate_kiwix_service() -> str:
    """
    Generate the Kiwix systemd service file.
    
    Kiwix serves ZIM files on port 8080.
    It must start before the agent runtime.
    """
    return """\
[Unit]
Description=Kiwix ZIM Server
Documentation=https://kiwix.org
After=network.target local-fs.target doomsday-first-boot.service
Wants=network.target

[Service]
Type=simple
User=root
ExecStartPre=/bin/bash -c 'rm -f /data/zim/library.xml; for zim in /data/zim/*.zim; do [ -f "$zim" ] && kiwix-manage /data/zim/library.xml add "$zim" || true; done'
ExecStart=/usr/bin/kiwix-serve --port=8080 --library /data/zim/library.xml
EnvironmentFile=-/etc/doomsday/kiwix.conf
Restart=always
RestartSec=5
TimeoutStartSec=60

# Security hardening
NoNewPrivileges=yes
PrivateTmp=yes
ProtectSystem=strict
ProtectHome=yes
ReadWritePaths=/data/zim

[Install]
WantedBy=multi-user.target
"""


def generate_agent_runtime_service() -> str:
    """
    Generate the Agent Runtime systemd service file.
    
    The agent runtime is a FastAPI server that provides the chat API.
    It connects to Ollama and Kiwix to serve agent requests.
    """
    return """\
[Unit]
Description=Doomsday Agent Runtime
Documentation=https://github.com/your-repo/doomsday-os
After=network.target ollama.service kiwix.service local-fs.target
Wants=ollama.service kiwix.service

[Service]
Type=simple
User=doomsday
Group=doomsday
WorkingDirectory=/opt/doomsday
ExecStart=/opt/doomsday/venv/bin/python -m doomsday serve --port 8000 --host 0.0.0.0
Environment="DOOMSDAY_OLLAMA_HOST=http://localhost:11434"
Environment="DOOMSDAY_KIWIX_URL=http://localhost:8080"
Environment="DOOMSDAY_DATA_DIR=/data"
Environment="PYTHONPATH=/opt/doomsday/src"
Restart=always
RestartSec=5
TimeoutStartSec=120

# Wait for dependencies to be ready
ExecStartPre=/usr/local/bin/doomsday-wait-for-services

# Resource limits
LimitNOFILE=65536

# Security hardening
NoNewPrivileges=yes
PrivateTmp=yes
ProtectSystem=strict
ProtectHome=yes
ReadWritePaths=/data/conversations /data/agents

[Install]
WantedBy=multi-user.target
"""


def generate_doomsday_tui_service() -> str:
    """
    Generate the Doomsday TUI systemd service file.
    
    This runs on tty1 when booted in TUI mode.
    It auto-starts the Rust TUI chat interface.
    """
    return """\
[Unit]
Description=Doomsday TUI Interface
Documentation=https://github.com/your-repo/doomsday-os
After=agent-runtime.service
Requires=agent-runtime.service
ConditionPathExists=/etc/doomsday/mode-tui

[Service]
Type=simple
ExecStart=/usr/local/bin/doomsday-tui --api-url http://localhost:8000
StandardInput=tty
StandardOutput=tty
TTYPath=/dev/tty1
TTYReset=yes
TTYVHangup=yes
TTYVTDisallocate=yes
Restart=always
RestartSec=2

# Ensure TTY is available
ExecStartPre=/bin/sleep 2

[Install]
WantedBy=graphical.target
"""


def generate_doomsday_gui_service() -> str:
    """
    Generate the Doomsday GUI systemd service file.
    
    This starts a minimal Wayland compositor with a browser
    pointing to the web UI (served by the agent runtime on port 8000).
    """
    return """\
[Unit]
Description=Doomsday GUI Interface
Documentation=https://github.com/your-repo/doomsday-os
After=agent-runtime.service
Requires=agent-runtime.service
ConditionPathExists=/etc/doomsday/mode-gui

[Service]
Type=simple
User=doomsday
Group=doomsday
Environment="XDG_RUNTIME_DIR=/run/user/1000"
ExecStart=/usr/bin/labwc
ExecStartPost=/usr/bin/firefox --kiosk http://localhost:8000
Restart=always
RestartSec=5

[Install]
WantedBy=graphical.target
"""


def generate_wait_for_services_script() -> str:
    """
    Generate a script that waits for Ollama and Kiwix to be ready.
    
    Used by agent-runtime.service ExecStartPre.
    """
    return """\
#!/bin/bash
# Wait for Doomsday OS services to be ready

set -e

TIMEOUT=60
OLLAMA_URL="http://localhost:11434"
KIWIX_URL="http://localhost:8080"

echo "Waiting for Ollama..."
for i in $(seq 1 $TIMEOUT); do
    if curl -s "$OLLAMA_URL/api/tags" > /dev/null 2>&1; then
        echo "Ollama is ready."
        break
    fi
    if [ $i -eq $TIMEOUT ]; then
        echo "Timeout waiting for Ollama"
        exit 1
    fi
    sleep 1
done

echo "Waiting for Kiwix..."
for i in $(seq 1 $TIMEOUT); do
    if curl -s "$KIWIX_URL/" > /dev/null 2>&1; then
        echo "Kiwix is ready."
        break
    fi
    if [ $i -eq $TIMEOUT ]; then
        echo "Timeout waiting for Kiwix"
        exit 1
    fi
    sleep 1
done

echo "All services ready."
exit 0
"""


def generate_first_boot_service() -> str:
    """
    Generate the first-boot setup service.
    
    This runs once on first boot to:
    - Create required users/groups
    - Set up Kiwix library
    - Initialize conversation database
    """
    return """\
[Unit]
Description=Doomsday OS First Boot Setup
After=local-fs.target
Before=ollama.service kiwix.service
ConditionPathExists=!/data/.initialized

[Service]
Type=oneshot
ExecStart=/usr/local/bin/doomsday-first-boot
RemainAfterExit=yes

[Install]
WantedBy=multi-user.target
"""


def generate_first_boot_script() -> str:
    """
    Generate the first-boot setup script.
    
    This script handles the case where /data may not be mounted (e.g., when
    booting from USB without a separate data partition). In that case, it
    creates a tmpfs fallback at /data.
    """
    return """\
#!/bin/bash
# Doomsday OS First Boot Setup

set -e

echo "=== Doomsday OS First Boot Setup ==="

# Create users if they don't exist
echo "Creating service users..."
id ollama &>/dev/null || useradd -r -s /sbin/nologin ollama
id kiwix &>/dev/null || useradd -r -s /sbin/nologin kiwix
id doomsday &>/dev/null || useradd -r -s /sbin/nologin -d /opt/doomsday doomsday

# Check if /data is mounted (real partition)
if mountpoint -q /data; then
    echo "/data partition is mounted"
else
    echo "/data partition not found, using rootfs /data..."
    # /data should already exist from the build with ZIM files
    mkdir -p /data
fi

# Create data directories
echo "Creating data directories..."
mkdir -p /data/models
mkdir -p /data/zim
mkdir -p /data/conversations
mkdir -p /data/agents
mkdir -p /var/lib/ollama

# Set ownership
chown -R ollama:ollama /data/models /var/lib/ollama
chown -R kiwix:kiwix /data/zim
chown -R doomsday:doomsday /data/conversations /data/agents

# Create Ollama models symlink if needed
if [ ! -L /var/lib/ollama/models ]; then
    ln -sf /data/models /var/lib/ollama/models
fi

# Generate Kiwix library file
echo "Generating Kiwix library..."
rm -f /data/zim/library.xml
if command -v kiwix-manage &> /dev/null; then
    for zim in /data/zim/*.zim; do
        if [ -f "$zim" ]; then
            echo "Adding $zim to library..."
            kiwix-manage /data/zim/library.xml add "$zim" || true
        fi
    done
fi

# Mark as initialized
touch /data/.initialized

echo "=== First boot setup complete ==="
"""


def generate_zram_service() -> str:
    """
    Generate the zram memory compression service.
    
    Enables zram swap to improve memory efficiency on low-RAM systems.
    """
    return """\
[Unit]
Description=Enable zram swap
After=local-fs.target

[Service]
Type=oneshot
ExecStart=/usr/local/bin/doomsday-setup-zram
RemainAfterExit=yes

[Install]
WantedBy=multi-user.target
"""


def generate_zram_script() -> str:
    """
    Generate the zram setup script.
    """
    return """\
#!/bin/bash
# Configure zram for Doomsday OS

# Get total RAM in KB
TOTAL_RAM=$(grep MemTotal /proc/meminfo | awk '{print $2}')

# Use 50% of RAM for zram
ZRAM_SIZE=$((TOTAL_RAM / 2))

# Load zram module
modprobe zram

# Configure zram device
echo "lz4" > /sys/block/zram0/comp_algorithm
echo "${ZRAM_SIZE}K" > /sys/block/zram0/disksize

# Format and enable
mkswap /dev/zram0
swapon -p 100 /dev/zram0

echo "zram enabled: ${ZRAM_SIZE}KB"
"""
