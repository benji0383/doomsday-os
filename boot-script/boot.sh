#!/bin/bash
# ============================================================================
# Doomsday OS Boot Script
# ============================================================================
#
# This script bootstraps the Doomsday system from a folder containing:
#   - doomsday          (the fat binary)
#   - doomsday-data.tar.zst  (the data archive)
#
# Usage:
#   ./boot.sh /path/to/doomsday/folder
#
# The script will:
#   1. Prompt for keyboard layout
#   2. Extract the data archive if not already extracted
#   3. Start tmux with a horizontal split:
#      - Top pane (80%): TUI interface (after warmup)
#      - Bottom pane (20%): Backend server (doomsday serve)
#
# ============================================================================

# Enable error exit, but we'll handle errors gracefully
set -e

# Suppress kernel messages on console to avoid SELinux audit spam
# This prevents annoying dmesg audit logs from appearing during boot
dmesg -n 1 2>/dev/null || true

# Set up logging - use home directory for better compatibility
LOG_DIR="${HOME}/.local/share/doomsday/logs"
mkdir -p "$LOG_DIR" 2>/dev/null || true
BOOT_LOG="$LOG_DIR/boot.log"

# Simple logging function
log() {
    if [[ -n "$BOOT_LOG" && -d "$(dirname "$BOOT_LOG")" ]]; then
        echo "$(date '+%Y-%m-%d %H:%M:%S') - $1" >> "$BOOT_LOG" 2>/dev/null || true
    fi
}

log "========================================"
log "Doomsday Boot Script Started"
log "========================================"

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
MAGENTA='\033[0;35m'
NC='\033[0m'
BOLD='\033[1m'
DIM='\033[2m'

# ============================================================================
# Helper Functions
# ============================================================================

print_banner() {
    echo -e "${CYAN}"
    cat << 'EOF'

  _____                                _              ____   _____ 
 |  __ \                              | |            / __ \ / ____|
 | |  | | ___   ___  _ __ ___  ___  __| | __ _ _   _| |  | | (___  
 | |  | |/ _ \ / _ \| '_ ` _ \/ __|/ _` |/ _` | | | | |  | |\___ \ 
 | |__| | (_) | (_) | | | | | \__ \ (_| | (_| | |_| | |__| |____) |
 |_____/ \___/ \___/|_| |_| |_|___/\__,_|\__,_|\__, |\____/|_____/ 
                                                __/ |              
                                               |___/ 

              AI Agents for the End of the World

EOF
    echo -e "${NC}"
}

print_step() {
    echo -e "${CYAN}>>>${NC} ${BOLD}$1${NC}"
}

print_success() {
    echo -e "${GREEN}[OK]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
    exit 1
}

print_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

print_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

draw_line() {
    echo -e "${DIM}$(printf '%.0s─' {1..60})${NC}"
}

# ============================================================================
# Keyboard Layout Selection
# ============================================================================

select_keyboard_layout() {
    # Disable exit on error for this function to handle failures gracefully
    local old_set_e=$-
    set +e

    echo -e "${CYAN}"
    cat << 'EOF'


  _____                                _              ____   _____ 
 |  __ \                              | |            / __ \ / ____|
 | |  | | ___   ___  _ __ ___  ___  __| | __ _ _   _| |  | | (___  
 | |  | |/ _ \ / _ \| '_ ` _ \/ __|/ _` |/ _` | | | | |  | |\___ \ 
 | |__| | (_) | (_) | | | | | \__ \ (_| | (_| | |_| | |__| |____) |
 |_____/ \___/ \___/|_| |_| |_|___/\__,_|\__,_|\__, |\____/|_____/ 
                                                __/ |              
                                               |___/ 

              AI Agents for the End of the World

EOF
    echo -e "${NC}"

    echo -e "${BOLD}Welcome to Doomsday OS!${NC}"
    echo ""
    echo "Please select your keyboard layout:"
    echo ""

    # Common keyboard layouts
    local layouts=(
        "us:US English (QWERTY)"
        "uk:UK English (QWERTY)"
        "de:German (QWERTZ)"
        "fr:French (AZERTY)"
        "es:Spanish"
        "it:Italian"
        "pt:Portuguese"
        "nl:Dutch"
        "pl:Polish"
        "se:Swedish"
        "no:Norwegian"
        "dk:Danish"
        "fi:Finnish"
        "ch:Swiss German"
        "be:Belgian"
        "at:Austrian"
        "br:Brazilian (ABNT2)"
        "latam:Latin American"
        "cz:Czech"
        "hu:Hungarian"
        "ro:Romanian"
        "tr:Turkish"
        "ru:Russian"
        "ua:Ukrainian"
        "jp:Japanese"
        "kr:Korean"
        "cn:Chinese"
        "other:Other (will prompt for layout code)"
    )

    # Display options
    local i=1
    for layout in "${layouts[@]}"; do
        local code="${layout%%:*}"
        local name="${layout#*:}"
        printf "  %2d) %-10s %s\n" "$i" "[$code]" "$name"
        ((i++))
    done

    echo ""
    echo -n "Enter number (1-${#layouts[@]}) or layout code [us]: "
    read -r selection || selection=""

    # Check for cheat codes
    if [[ "$selection" == "shell" ]]; then
        echo ""
        print_info "Cheat code activated! Opening bash shell..."
        echo ""
        exec /bin/bash
    fi

    if [[ "$selection" == "skip" ]]; then
        echo ""
        print_info "Skipping keyboard layout selection, using default (us)"
        echo ""
        return
    fi

    local selected_layout="us"

    # Handle numeric selection
    if [[ "$selection" =~ ^[0-9]+$ ]]; then
        if (( selection >= 1 && selection <= ${#layouts[@]} )); then
            local idx=$((selection - 1))
            selected_layout="${layouts[$idx]%%:*}"
        fi
    elif [[ -n "$selection" ]]; then
        # Handle direct code entry
        selected_layout="$selection"
    fi

    # Handle "other" option
    if [[ "$selected_layout" == "other" ]]; then
        echo ""
        echo "Enter keyboard layout code (e.g., us, uk, de, fr):"
        read -r selected_layout || selected_layout=""
        [[ -z "$selected_layout" ]] && selected_layout="us"
    fi

    # Apply the keyboard layout
    echo ""
    print_step "Setting keyboard layout to: $selected_layout"

    if command -v loadkeys &> /dev/null; then
        if sudo loadkeys "$selected_layout" 2>/dev/null; then
            print_success "Keyboard layout set to: $selected_layout"
        else
            print_warn "Failed to set keyboard layout, using default (us)"
            sudo loadkeys us 2>/dev/null || true
            selected_layout="us"
        fi
    else
        print_warn "loadkeys not available, keyboard layout may not be set"
    fi

    # Save for persistence using sudo (ignore errors)
    if [[ -d /etc/vconsole.conf.d ]]; then
        echo "KEYMAP=$selected_layout" | sudo tee /etc/vconsole.conf.d/doomsday.conf > /dev/null 2>/dev/null || true
    elif [[ -f /etc/vconsole.conf ]]; then
        # Update existing file
        if grep -q "^KEYMAP=" /etc/vconsole.conf 2>/dev/null; then
            sudo sed -i "s/^KEYMAP=.*/KEYMAP=$selected_layout/" /etc/vconsole.conf 2>/dev/null || true
        else
            echo "KEYMAP=$selected_layout" | sudo tee -a /etc/vconsole.conf > /dev/null 2>/dev/null || true
        fi
    fi

    # Also set for X11 if available using sudo (ignore errors)
    if [[ -d /etc/X11/xorg.conf.d ]]; then
        sudo tee /etc/X11/xorg.conf.d/00-keyboard.conf > /dev/null 2>/dev/null << EOF || true
Section "InputClass"
    Identifier "system-keyboard"
    MatchIsKeyboard "on"
    Option "XkbLayout" "$selected_layout"
EndSection
EOF
    fi

    echo ""
    echo -e "${DIM}Press Enter to continue...${NC}"
    read -r || true
    clear

    # Restore exit on error if it was set
    if [[ "$old_set_e" == *e* ]]; then
        set -e
    fi
}

# ============================================================================
# Keyboard Layout Selection (First Thing)
# ============================================================================

# Only prompt for keyboard if we're on a real TTY (not in tmux or over SSH)
if [[ -t 0 ]] && [[ -z "${TMUX:-}" ]] && [[ -z "${SSH_CONNECTION:-}" ]]; then
    select_keyboard_layout
fi

# ============================================================================
# Argument Parsing
# ============================================================================

if [ $# -lt 1 ]; then
    echo "Usage: $0 <doomsday-folder>"
    echo ""
    echo "Arguments:"
    echo "  doomsday-folder  Path to folder containing doomsday binary and data archive"
    echo ""
    echo "Example:"
    echo "  $0 ./dist"
    echo "  $0 /opt/doomsday"
    exit 1
fi

DOOMSDAY_PATH="$1"

# Handle case where user passes the tar file instead of the folder
if [[ "$DOOMSDAY_PATH" == *.tar ]] || [[ "$DOOMSDAY_PATH" == *.tar.zst ]]; then
    DOOMSDAY_FOLDER="$(dirname "$DOOMSDAY_PATH")"
else
    DOOMSDAY_FOLDER="$DOOMSDAY_PATH"
fi

# Resolve to absolute path
DOOMSDAY_FOLDER="$(cd "$DOOMSDAY_FOLDER" 2>/dev/null && pwd)"

# ============================================================================
# Validation
# ============================================================================

clear
print_banner

print_step "Validating installation..."
draw_line

# Look for binary in the data folder first, then in PATH
if [ -f "$DOOMSDAY_FOLDER/doomsday" ]; then
    BINARY="$DOOMSDAY_FOLDER/doomsday"
elif command -v doomsday &> /dev/null; then
    BINARY="$(command -v doomsday)"
else
    BINARY="$DOOMSDAY_FOLDER/doomsday"  # Default for error message
fi

DATA_DIR="$DOOMSDAY_FOLDER/data"

# Find data archive (prefer .zst, fallback to .tar)
if [ -f "$DOOMSDAY_FOLDER/doomsday-data.tar.zst" ]; then
    DATA_ARCHIVE="$DOOMSDAY_FOLDER/doomsday-data.tar.zst"
elif [ -f "$DOOMSDAY_FOLDER/doomsday-data.tar" ]; then
    DATA_ARCHIVE="$DOOMSDAY_FOLDER/doomsday-data.tar"
else
    DATA_ARCHIVE="$DOOMSDAY_FOLDER/doomsday-data.tar.zst"  # Default for error message
fi
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

# Check folder exists
if [ ! -d "$DOOMSDAY_FOLDER" ]; then
    print_error "Folder not found: $DOOMSDAY_FOLDER"
fi
print_success "Folder: $DOOMSDAY_FOLDER"

# Check binary exists
if [ ! -f "$BINARY" ]; then
    print_error "Binary not found. Tried: $DOOMSDAY_FOLDER/doomsday and 'doomsday' in PATH"
fi
if [ ! -x "$BINARY" ]; then
    chmod +x "$BINARY"
fi
BINARY_SIZE=$(du -h "$BINARY" | cut -f1)
print_success "Binary: doomsday ($BINARY_SIZE)"

# Check data archive - the launcher will handle extraction to its cache
if [ -f "$DATA_ARCHIVE" ]; then
    ARCHIVE_SIZE=$(du -h "$DATA_ARCHIVE" | cut -f1)
    ARCHIVE_NAME=$(basename "$DATA_ARCHIVE")
    print_success "Data archive: $ARCHIVE_NAME ($ARCHIVE_SIZE)"
else
    print_error "Data archive not found: $DATA_ARCHIVE"
fi

# Check tmux is available
if ! command -v tmux &> /dev/null; then
    print_error "tmux is required but not installed. Install with: sudo dnf install tmux"
fi
print_success "tmux: $(tmux -V)"

echo ""

# ============================================================================
# Error Handler
# ============================================================================

cleanup_on_error() {
    local exit_code=$?
    echo ""
    echo "========================================"
    echo "BOOT SCRIPT FAILED with exit code: $exit_code"
    echo "Time: $(date)"
    echo "Log saved to: $BOOT_LOG"
    echo "========================================"
    echo ""
    log "SCRIPT FAILED with exit code: $exit_code"
    echo "Press Enter to exit..."
    read -r || true
    exit $exit_code
}

trap cleanup_on_error ERR

# ============================================================================
# Pre-flight Checks
# ============================================================================

print_step "Running pre-flight checks..."
draw_line

# Check available disk space in home directory (need at least 3GB for extraction)
HOME_SPACE=$(df -BG "$HOME" | awk 'NR==2 {print $4}' | sed 's/G//')
if [ "$HOME_SPACE" -lt 3 ]; then
    print_warn "Low disk space in home directory: ${HOME_SPACE}GB available"
    print_warn "Doomsday needs at least 3GB to extract the embedded archive"
    echo ""
    echo -e "${YELLOW}Continue anyway? [y/N]${NC} "
    read -r response
    if [[ ! "$response" =~ ^[Yy]$ ]]; then
        exit 1
    fi
else
    print_success "Disk space: ${HOME_SPACE}GB available"
fi

# Ensure cache directory exists and has proper permissions
CACHE_DIR="$HOME/.cache/doomsday"
if [ ! -d "$CACHE_DIR" ]; then
    mkdir -p "$CACHE_DIR" 2>/dev/null || {
        print_error "Failed to create cache directory: $CACHE_DIR"
    }
fi

# Check if we can write to cache directory
if [ ! -w "$CACHE_DIR" ]; then
    print_error "Cannot write to cache directory: $CACHE_DIR"
fi
print_success "Cache directory: $CACHE_DIR"

echo ""

# ============================================================================
# Launch tmux session
# ============================================================================

print_step "Starting Doomsday..."
draw_line

SESSION_NAME="doomsday"

# Log the tmux launch command
log "Launching tmux session..."

# Kill existing session if any
tmux kill-session -t "$SESSION_NAME" 2>/dev/null || true

# Create new session (detached)
# The session starts with the server in the main pane
tmux new-session -d -s "$SESSION_NAME" -x "$(tput cols)" -y "$(tput lines)"

# Split horizontally: top 80%, bottom 20%
tmux split-window -v -p 20 -t "$SESSION_NAME"

# Bottom pane (pane 1): Run the server (launcher will extract data to cache)
tmux send-keys -t "$SESSION_NAME:0.1" "cd '$DOOMSDAY_FOLDER' && '$BINARY' serve --data '$DATA_ARCHIVE'" Enter

# Top pane (pane 0): Run the TUI warmup script
tmux send-keys -t "$SESSION_NAME:0.0" "'$SCRIPT_DIR/run-tui.sh' '$BINARY' '$DATA_ARCHIVE'" Enter

# Select top pane
tmux select-pane -t "$SESSION_NAME:0.0"

print_success "tmux session '$SESSION_NAME' created"
print_info "Layout: Top (TUI) 80% | Bottom (Server) 20%"
echo ""

# ============================================================================
# Attach to session
# ============================================================================

print_step "Attaching to session..."
draw_line
print_info "Press Ctrl+B then D to detach"
print_info "Press Ctrl+C in bottom pane to stop server"
echo ""

sleep 1
exec tmux attach-session -t "$SESSION_NAME"
