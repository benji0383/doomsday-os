"""
First-boot initialization TUI for Doomsday OS.

This module generates scripts and service files for the first-boot
initialization sequence that displays progress to the user.

The first-boot TUI shows:
1. Service startup status (Ollama, Kiwix, Agent Runtime)
2. Model loading progress
3. Health checks
4. Transition to the main interface

This provides a polished boot experience rather than showing raw systemd output.
"""


def generate_first_boot_tui_script() -> str:
    """
    Generate the first-boot TUI script.
    
    This script displays a branded progress screen during first boot,
    showing the status of each service as it starts up.
    """
    return r'''#!/bin/bash
# Doomsday OS First Boot TUI
# Displays initialization progress to the user

set -e

# Terminal colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
BOLD='\033[1m'
NC='\033[0m' # No Color

# Clear screen
clear

# Print centered text
print_centered() {
    local text="$1"
    local width=${2:-80}
    local padding=$(( (width - ${#text}) / 2 ))
    printf "%*s%s%*s\n" $padding "" "$text" $padding ""
}

# Print the banner
print_banner() {
    echo -e "${CYAN}"
    cat << 'EOF'
 ╔═══════════════════════════════════════════════════════════════════════╗
 ║                                                                       ║
 ║   ██████╗  ██████╗  ██████╗ ███╗   ███╗███████╗██████╗  █████╗ ██╗   ║
 ║   ██╔══██╗██╔═══██╗██╔═══██╗████╗ ████║██╔════╝██╔══██╗██╔══██╗╚██╗  ║
 ║   ██║  ██║██║   ██║██║   ██║██╔████╔██║███████╗██║  ██║███████║ ██║  ║
 ║   ██║  ██║██║   ██║██║   ██║██║╚██╔╝██║╚════██║██║  ██║██╔══██║ ██║  ║
 ║   ██████╔╝╚██████╔╝╚██████╔╝██║ ╚═╝ ██║███████║██████╔╝██║  ██║██╔╝  ║
 ║   ╚═════╝  ╚═════╝  ╚═════╝ ╚═╝     ╚═╝╚══════╝╚═════╝ ╚═╝  ╚═╝╚═╝   ║
 ║                                                                       ║
 ║              AI Agents for the End of the World v1.0                  ║
 ║                                                                       ║
 ╚═══════════════════════════════════════════════════════════════════════╝
EOF
    echo -e "${NC}"
}

# Status indicators
status_pending() {
    echo -e "  ${YELLOW}○${NC} $1"
}

status_working() {
    echo -e "  ${YELLOW}◐${NC} $1..."
}

status_ok() {
    echo -e "\r  ${GREEN}●${NC} $1                    "
}

status_fail() {
    echo -e "\r  ${RED}✗${NC} $1 (FAILED)          "
}

# Wait for a service to be ready
wait_for_service() {
    local name="$1"
    local url="$2"
    local timeout="${3:-60}"
    local display_name="$4"
    
    status_working "$display_name"
    
    for i in $(seq 1 $timeout); do
        if curl -s --connect-timeout 1 "$url" > /dev/null 2>&1; then
            status_ok "$display_name"
            return 0
        fi
        sleep 1
    done
    
    status_fail "$display_name"
    return 1
}

# Check systemd service status
wait_for_systemd_service() {
    local service="$1"
    local display_name="$2"
    local timeout="${3:-30}"
    
    status_working "$display_name"
    
    for i in $(seq 1 $timeout); do
        if systemctl is-active --quiet "$service"; then
            status_ok "$display_name"
            return 0
        fi
        sleep 1
    done
    
    status_fail "$display_name"
    return 1
}

# Get system info
get_ram_gb() {
    local ram_kb=$(grep MemTotal /proc/meminfo | awk '{print $2}')
    echo $((ram_kb / 1024 / 1024))
}

# Main initialization sequence
main() {
    print_banner
    
    echo ""
    echo -e "${BOLD}  System Information${NC}"
    echo "  ─────────────────────────────────────────────────────"
    echo -e "  ${CYAN}RAM:${NC} $(get_ram_gb)GB available"
    echo -e "  ${CYAN}CPU:${NC} $(nproc) cores"
    echo ""
    
    echo -e "${BOLD}  Initializing Services${NC}"
    echo "  ─────────────────────────────────────────────────────"
    
    local all_ok=true
    
    # Wait for zram (quick)
    if systemctl is-enabled --quiet doomsday-zram.service 2>/dev/null; then
        wait_for_systemd_service "doomsday-zram.service" "Memory Compression (zram)" 10 || true
    else
        status_ok "Memory Compression (zram) [skipped]"
    fi
    
    # Wait for Ollama
    wait_for_service "ollama" "http://localhost:11434/api/tags" 60 "Ollama LLM Server" || all_ok=false
    
    # Wait for Kiwix
    wait_for_service "kiwix" "http://localhost:8080/" 30 "Kiwix Knowledge Server" || all_ok=false
    
    # Wait for Agent Runtime
    wait_for_service "agent-runtime" "http://localhost:8000/api/health" 60 "Agent Runtime API" || all_ok=false
    
    echo ""
    
    # Model warmup (optional)
    echo -e "${BOLD}  Loading AI Model${NC}"
    echo "  ─────────────────────────────────────────────────────"
    
    status_working "Warming up language model"
    
    # Send a simple request to warm up the model
    if curl -s -X POST "http://localhost:8000/api/chat" \
        -H "Content-Type: application/json" \
        -d '{"agent_id":"general","message":"ping"}' \
        --connect-timeout 5 \
        --max-time 120 > /dev/null 2>&1; then
        status_ok "Language model ready"
    else
        status_ok "Language model ready [warmup skipped]"
    fi
    
    echo ""
    
    # Health check summary
    echo -e "${BOLD}  Health Check${NC}"
    echo "  ─────────────────────────────────────────────────────"
    
    local health_response=$(curl -s "http://localhost:8000/api/health" 2>/dev/null || echo '{}')
    
    if echo "$health_response" | grep -q '"status":"healthy"'; then
        echo -e "  ${GREEN}●${NC} System Status: ${GREEN}HEALTHY${NC}"
        
        # Extract active model
        local active_model=$(echo "$health_response" | grep -o '"active_model":"[^"]*"' | cut -d'"' -f4)
        if [ -n "$active_model" ]; then
            echo -e "  ${CYAN}●${NC} Active Model: ${active_model}"
        fi
    else
        echo -e "  ${YELLOW}●${NC} System Status: ${YELLOW}DEGRADED${NC}"
        all_ok=false
    fi
    
    # Count available agents
    local agents_response=$(curl -s "http://localhost:8000/api/agents" 2>/dev/null || echo '{"agents":[]}')
    local agent_count=$(echo "$agents_response" | grep -o '"id"' | wc -l)
    echo -e "  ${CYAN}●${NC} Available Agents: ${agent_count}"
    
    echo ""
    echo "  ─────────────────────────────────────────────────────"
    
    if [ "$all_ok" = true ]; then
        echo ""
        echo -e "  ${GREEN}${BOLD}✓ Doomsday OS is ready!${NC}"
        echo ""
        echo -e "  ${CYAN}Starting interface in 3 seconds...${NC}"
        sleep 3
    else
        echo ""
        echo -e "  ${YELLOW}${BOLD}⚠ Some services may not be fully operational${NC}"
        echo ""
        echo -e "  Press any key to continue or wait 10 seconds..."
        read -t 10 -n 1 || true
    fi
    
    echo ""
    clear
}

# Run main
main "$@"
'''


def generate_first_boot_tui_service() -> str:
    """
    Generate the systemd service for the first-boot TUI.
    
    This runs the TUI progress display on first boot before
    transitioning to the main interface.
    """
    return """\
[Unit]
Description=Doomsday OS First Boot Progress Display
After=multi-user.target ollama.service kiwix.service agent-runtime.service
Before=doomsday-tui.service doomsday-gui.service
ConditionPathExists=!/data/.first-boot-complete

[Service]
Type=oneshot
ExecStart=/usr/local/bin/doomsday-first-boot-tui
ExecStartPost=/usr/bin/touch /data/.first-boot-complete
StandardInput=tty
StandardOutput=tty
TTYPath=/dev/tty1
TTYReset=yes
TTYVHangup=yes

[Install]
WantedBy=graphical.target
"""


def generate_boot_mode_selector_script() -> str:
    """
    Generate a script that determines the boot mode (TUI or GUI).
    
    This is called during boot to set up the appropriate mode
    based on GRUB selection or configuration.
    """
    return r'''#!/bin/bash
# Doomsday OS Boot Mode Selector

# Check for boot parameter
if grep -q "doomsday.mode=gui" /proc/cmdline; then
    touch /etc/doomsday/mode-gui
    rm -f /etc/doomsday/mode-tui
    echo "GUI mode selected"
elif grep -q "doomsday.mode=tui" /proc/cmdline; then
    touch /etc/doomsday/mode-tui
    rm -f /etc/doomsday/mode-gui
    echo "TUI mode selected"
else
    # Default to TUI mode
    touch /etc/doomsday/mode-tui
    rm -f /etc/doomsday/mode-gui
    echo "Defaulting to TUI mode"
fi
'''


def generate_boot_mode_service() -> str:
    """
    Generate the systemd service for boot mode selection.
    """
    return """\
[Unit]
Description=Doomsday OS Boot Mode Selector
DefaultDependencies=no
After=local-fs.target
Before=sysinit.target

[Service]
Type=oneshot
ExecStart=/usr/local/bin/doomsday-select-boot-mode
RemainAfterExit=yes

[Install]
WantedBy=sysinit.target
"""


def generate_console_getty_override() -> str:
    """
    Generate a systemd override for getty on tty1.
    
    This configures autologin and runs the TUI on boot.
    """
    return """\
[Service]
ExecStart=
ExecStart=-/sbin/agetty --autologin root --noclear %I $TERM
"""


def get_all_first_boot_files() -> dict[str, str]:
    """
    Get all first-boot related files as a dictionary.
    
    Returns:
        Dictionary mapping file paths to content
    """
    return {
        # Scripts
        "usr/local/bin/doomsday-first-boot-tui": generate_first_boot_tui_script(),
        "usr/local/bin/doomsday-select-boot-mode": generate_boot_mode_selector_script(),
        
        # Services
        "etc/systemd/system/doomsday-first-boot-tui.service": generate_first_boot_tui_service(),
        "etc/systemd/system/doomsday-boot-mode.service": generate_boot_mode_service(),
        
        # Getty override for TUI mode autologin
        "etc/systemd/system/getty@tty1.service.d/override.conf": generate_console_getty_override(),
        
        # Mode marker directories (touch files will be created at boot)
        "etc/doomsday/.gitkeep": "",
    }
