#!/bin/bash
# ============================================================================
# Doomsday OS Installer
# ============================================================================
#
# This script installs Doomsday OS on a Linux system.
#
# Usage:
#   ./install.sh --dist /path/to/dist
#
# Options:
#   --dist <path>          Path to dist folder containing doomsday binary
#                          and data pack (.tar or .tar.zst)
#   --prefix <path>        Installation prefix (default: /usr/local)
#   --data-dir <path>      Where to store data (default: /opt/doomsday)
#   --set-auto-login       Configure autologin for current user (TTY1)
#   --set-auto-startup     Configure auto-startup on login
#   --user <username>      User to configure autologin/startup for
#                          (default: current user)
#   --help                 Show this help message
#
# Run modes:
#   Normal install (no flags):
#     - Installs doomsday binary to PATH
#     - Installs data pack
#     - Extracts data
#     - Creates doomsday-boot script
#
#   Post-install mode (--set-auto-login --set-auto-startup):
#     - Same as above, plus:
#     - Configures autologin on TTY1
#     - Configures auto-startup on login
#
# ============================================================================

set -e

# ============================================================================
# Configuration Defaults
# ============================================================================

PREFIX="/usr/local"
DATA_DIR="/opt/doomsday"
BOOT_SCRIPTS_DIR="/opt/doomsday/boot-script"
DIST_PATH=""
SET_AUTO_LOGIN=false
SET_AUTO_STARTUP=false
TARGET_USER="${SUDO_USER:-$USER}"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

# ============================================================================
# Colors and Output
# ============================================================================

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
NC='\033[0m'
BOLD='\033[1m'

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
    echo -e "${RED}[ERROR]${NC} $1" >&2
    exit 1
}

print_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

print_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

# ============================================================================
# Help
# ============================================================================

show_help() {
    cat << 'EOF'
Doomsday OS Installer

Usage:
  ./install.sh --dist /path/to/dist [OPTIONS]

Required:
  --dist <path>          Path to dist folder containing:
                         - doomsday (fat binary)
                         - doomsday-data.tar or doomsday-data.tar.zst

Options:
  --prefix <path>        Installation prefix for binaries (default: /usr/local)
  --data-dir <path>      Where to store data archive and extracted data
                         (default: /opt/doomsday)
  --user <username>      User to configure autologin/startup for
                         (default: current user)
  --set-auto-login       Configure autologin on TTY1 for the user
  --set-auto-startup     Configure auto-startup of doomsday-boot on login
  --help                 Show this help message

Examples:
  # Normal installation
  sudo ./install.sh --dist ./dist

  # Full post-install setup (for fresh distro)
  sudo ./install.sh --dist ./dist --set-auto-login --set-auto-startup

  # Custom paths
  sudo ./install.sh --dist ./dist --prefix /opt/bin --data-dir /srv/doomsday

  # For a specific user
  sudo ./install.sh --dist ./dist --user doomsday --set-auto-login

After installation:
  - Run 'doomsday-boot' to start Doomsday OS
  - Or run 'doomsday serve --data /opt/doomsday/data' directly

EOF
    exit 0
}

# ============================================================================
# Argument Parsing
# ============================================================================

parse_args() {
    while [[ $# -gt 0 ]]; do
        case "$1" in
            --dist)
                DIST_PATH="$2"
                shift 2
                ;;
            --prefix)
                PREFIX="$2"
                shift 2
                ;;
            --data-dir)
                DATA_DIR="$2"
                shift 2
                ;;
            --user)
                TARGET_USER="$2"
                shift 2
                ;;
            --set-auto-login)
                SET_AUTO_LOGIN=true
                shift
                ;;
            --set-auto-startup)
                SET_AUTO_STARTUP=true
                shift
                ;;
            --help|-h)
                show_help
                ;;
            *)
                print_error "Unknown option: $1"
                ;;
        esac
    done

    # Validate required arguments
    if [[ -z "$DIST_PATH" ]]; then
        print_error "Missing required argument: --dist <path>"
    fi

    # Resolve to absolute path
    if [[ -d "$DIST_PATH" ]]; then
        DIST_PATH="$(cd "$DIST_PATH" && pwd)"
    else
        print_error "Dist path does not exist: $DIST_PATH"
    fi
}

# ============================================================================
# Validation
# ============================================================================

check_root() {
    if [[ $EUID -ne 0 ]]; then
        print_error "This script must be run as root (use sudo)"
    fi
}

validate_dist() {
    print_step "Validating dist folder..."

    # Check for doomsday binary
    if [[ ! -f "$DIST_PATH/doomsday" ]]; then
        print_error "Doomsday binary not found: $DIST_PATH/doomsday"
    fi
    print_success "Found doomsday binary"

    # Check for data pack
    if [[ -f "$DIST_PATH/doomsday-data.tar.zst" ]]; then
        DATA_PACK="$DIST_PATH/doomsday-data.tar.zst"
    elif [[ -f "$DIST_PATH/doomsday-data.tar" ]]; then
        DATA_PACK="$DIST_PATH/doomsday-data.tar"
    else
        print_error "Data pack not found. Expected doomsday-data.tar or doomsday-data.tar.zst in $DIST_PATH"
    fi
    DATA_PACK_NAME=$(basename "$DATA_PACK")
    print_success "Found data pack: $DATA_PACK_NAME"

    # Check for boot scripts in project
    BOOT_SCRIPTS_SRC="$PROJECT_ROOT/boot-script"
    if [[ ! -d "$BOOT_SCRIPTS_SRC" ]]; then
        print_error "Boot scripts not found at: $BOOT_SCRIPTS_SRC"
    fi
    print_success "Found boot scripts"

    # Validate user exists
    if ! id "$TARGET_USER" &>/dev/null; then
        print_error "User does not exist: $TARGET_USER"
    fi
    print_success "Target user: $TARGET_USER"

    echo ""
}

# ============================================================================
# Installation Functions
# ============================================================================

install_binary() {
    print_step "Installing doomsday binary..."

    local bin_dir="$PREFIX/bin"
    mkdir -p "$bin_dir"

    cp "$DIST_PATH/doomsday" "$bin_dir/doomsday"
    chmod +x "$bin_dir/doomsday"

    print_success "Installed: $bin_dir/doomsday"
}

install_data_pack() {
    print_step "Installing data pack..."

    mkdir -p "$DATA_DIR"

    # Copy data pack
    cp "$DATA_PACK" "$DATA_DIR/"

    local installed_pack="$DATA_DIR/$DATA_PACK_NAME"
    local size=$(du -h "$installed_pack" | cut -f1)

    print_success "Installed: $installed_pack ($size)"
}

extract_data() {
    print_step "Extracting data pack..."

    local bin_path="$PREFIX/bin/doomsday"
    local data_pack_path="$DATA_DIR/$DATA_PACK_NAME"
    local extract_dir="$DATA_DIR/data"

    # Use doomsday extract command
    print_info "Running: doomsday extract --data $data_pack_path --output $extract_dir"

    "$bin_path" extract --data "$data_pack_path" --output "$extract_dir"

    # Set ownership
    chown -R "$TARGET_USER:$(id -gn "$TARGET_USER")" "$extract_dir"

    print_success "Extracted data to: $extract_dir"
}

install_boot_scripts() {
    print_step "Installing boot scripts..."

    mkdir -p "$BOOT_SCRIPTS_DIR"

    # Copy all boot scripts
    cp -r "$BOOT_SCRIPTS_SRC/"* "$BOOT_SCRIPTS_DIR/"
    chmod +x "$BOOT_SCRIPTS_DIR/"*.sh

    print_success "Installed boot scripts to: $BOOT_SCRIPTS_DIR"
}

create_doomsday_boot() {
    print_step "Creating doomsday-boot command..."

    local bin_dir="$PREFIX/bin"
    local boot_script="$bin_dir/doomsday-boot"

    cat > "$boot_script" << EOF
#!/bin/bash
# Doomsday OS Boot Wrapper
# Generated by installer on $(date)
#
# This script launches Doomsday OS with the installed data pack.
#
# Usage:
#   doomsday-boot
#

exec "$BOOT_SCRIPTS_DIR/boot.sh" "$DATA_DIR"
EOF

    chmod +x "$boot_script"

    print_success "Created: $boot_script"
}

configure_autologin() {
    if [[ "$SET_AUTO_LOGIN" != true ]]; then
        return
    fi

    print_step "Configuring autologin for user: $TARGET_USER"

    # Create systemd override for getty@tty1
    local override_dir="/etc/systemd/system/getty@tty1.service.d"
    mkdir -p "$override_dir"

    cat > "$override_dir/autologin.conf" << EOF
[Service]
ExecStart=
ExecStart=-/sbin/agetty --autologin $TARGET_USER --noclear %I \$TERM
EOF

    # Reload systemd
    systemctl daemon-reload

    print_success "Autologin configured on TTY1"
}

configure_auto_startup() {
    if [[ "$SET_AUTO_STARTUP" != true ]]; then
        return
    fi

    print_step "Configuring auto-startup for user: $TARGET_USER"

    # Get user's home directory
    local user_home=$(eval echo "~$TARGET_USER")

    # Create .bash_profile with auto-startup
    local profile_file="$user_home/.bash_profile"

    # Backup existing .bash_profile if it exists
    if [[ -f "$profile_file" ]]; then
        cp "$profile_file" "$profile_file.backup.$(date +%Y%m%d%H%M%S)"
        print_info "Backed up existing .bash_profile"
    fi

    cat > "$profile_file" << 'EOF'
#!/bin/bash
# Doomsday OS Auto-Startup
# Generated by installer

# Source .bashrc if it exists
if [ -f ~/.bashrc ]; then
    . ~/.bashrc
fi

# Only auto-start on TTY1 and if not already started
if [ -z "$DOOMSDAY_STARTED" ] && [ "$(tty)" = "/dev/tty1" ]; then
    export DOOMSDAY_STARTED=1
    clear
    exec doomsday-boot
fi
EOF

    # Set ownership
    chown "$TARGET_USER:$(id -gn "$TARGET_USER")" "$profile_file"
    chmod 644 "$profile_file"

    print_success "Auto-startup configured in: $profile_file"
}

# ============================================================================
# Summary
# ============================================================================

print_summary() {
    echo ""
    echo -e "${GREEN}════════════════════════════════════════════════════════════${NC}"
    echo -e "${GREEN}          Installation Complete!${NC}"
    echo -e "${GREEN}════════════════════════════════════════════════════════════${NC}"
    echo ""
    echo -e "${BOLD}Installed components:${NC}"
    echo "  • Binary:       $PREFIX/bin/doomsday"
    echo "  • Boot script:  $PREFIX/bin/doomsday-boot"
    echo "  • Data pack:    $DATA_DIR/$DATA_PACK_NAME"
    echo "  • Data:         $DATA_DIR/data/"
    echo "  • Boot scripts: $BOOT_SCRIPTS_DIR/"
    echo ""

    if [[ "$SET_AUTO_LOGIN" == true ]]; then
        echo "  • Autologin:    Enabled for $TARGET_USER on TTY1"
    fi

    if [[ "$SET_AUTO_STARTUP" == true ]]; then
        echo "  • Auto-startup: Enabled in $TARGET_USER's .bash_profile"
    fi

    echo ""
    echo -e "${BOLD}Usage:${NC}"
    echo "  doomsday-boot              # Start Doomsday OS (TUI mode)"
    echo "  doomsday --help            # Show doomsday CLI help"
    echo ""

    if [[ "$SET_AUTO_LOGIN" == true ]] && [[ "$SET_AUTO_STARTUP" == true ]]; then
        echo -e "${YELLOW}Note: On next reboot, Doomsday OS will start automatically.${NC}"
    else
        echo -e "${BLUE}Tip: Run 'doomsday-boot' to start Doomsday OS${NC}"
    fi
    echo ""
}

# ============================================================================
# Main
# ============================================================================

main() {
    print_banner
    parse_args "$@"
    check_root
    validate_dist

    # Installation steps
    install_binary
    install_data_pack
    extract_data
    install_boot_scripts
    create_doomsday_boot

    # Optional configuration
    configure_autologin
    configure_auto_startup

    # Done
    print_summary
}

main "$@"
