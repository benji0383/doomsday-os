#!/bin/bash
# ============================================================================
# Doomsday OS Uninstaller
# ============================================================================
#
# This script removes Doomsday OS from a Linux system.
#
# Usage:
#   ./uninstall.sh [OPTIONS]
#
# Options:
#   --prefix <path>        Installation prefix (default: /usr/local)
#   --data-dir <path>      Data directory (default: /opt/doomsday)
#   --keep-data            Keep extracted data (only remove binaries)
#   --user <username>      User to remove autologin/startup for
#   --help                 Show this help message
#
# ============================================================================

set -e

# ============================================================================
# Configuration Defaults
# ============================================================================

PREFIX="/usr/local"
DATA_DIR="/opt/doomsday"
KEEP_DATA=false
TARGET_USER="${SUDO_USER:-$USER}"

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
Doomsday OS Uninstaller

Usage:
  sudo ./uninstall.sh [OPTIONS]

Options:
  --prefix <path>        Installation prefix (default: /usr/local)
  --data-dir <path>      Data directory (default: /opt/doomsday)
  --keep-data            Keep extracted data (only remove binaries)
  --user <username>      User to remove autologin/startup for
  --help                 Show this help message

Examples:
  # Full uninstall
  sudo ./uninstall.sh

  # Keep data but remove binaries
  sudo ./uninstall.sh --keep-data

  # Custom paths
  sudo ./uninstall.sh --prefix /opt/bin --data-dir /srv/doomsday

EOF
    exit 0
}

# ============================================================================
# Argument Parsing
# ============================================================================

parse_args() {
    while [[ $# -gt 0 ]]; do
        case "$1" in
            --prefix)
                PREFIX="$2"
                shift 2
                ;;
            --data-dir)
                DATA_DIR="$2"
                shift 2
                ;;
            --keep-data)
                KEEP_DATA=true
                shift
                ;;
            --user)
                TARGET_USER="$2"
                shift 2
                ;;
            --help|-h)
                show_help
                ;;
            *)
                print_error "Unknown option: $1"
                ;;
        esac
    done
}

# ============================================================================
# Validation
# ============================================================================

check_root() {
    if [[ $EUID -ne 0 ]]; then
        print_error "This script must be run as root (use sudo)"
    fi
}

# ============================================================================
# Uninstallation Functions
# ============================================================================

remove_binaries() {
    print_step "Removing binaries..."

    local bin_dir="$PREFIX/bin"

    if [[ -f "$bin_dir/doomsday" ]]; then
        rm -f "$bin_dir/doomsday"
        print_success "Removed: $bin_dir/doomsday"
    else
        print_info "Binary not found: $bin_dir/doomsday"
    fi

    if [[ -f "$bin_dir/doomsday-boot" ]]; then
        rm -f "$bin_dir/doomsday-boot"
        print_success "Removed: $bin_dir/doomsday-boot"
    else
        print_info "Boot script not found: $bin_dir/doomsday-boot"
    fi
}

remove_data() {
    if [[ "$KEEP_DATA" == true ]]; then
        print_info "Keeping data directory (--keep-data specified)"
        return
    fi

    print_step "Removing data directory..."

    if [[ -d "$DATA_DIR" ]]; then
        rm -rf "$DATA_DIR"
        print_success "Removed: $DATA_DIR"
    else
        print_info "Data directory not found: $DATA_DIR"
    fi
}

remove_autologin() {
    print_step "Removing autologin configuration..."

    local override_file="/etc/systemd/system/getty@tty1.service.d/autologin.conf"

    if [[ -f "$override_file" ]]; then
        rm -f "$override_file"
        rmdir "/etc/systemd/system/getty@tty1.service.d" 2>/dev/null || true
        systemctl daemon-reload
        print_success "Removed autologin configuration"
    else
        print_info "Autologin not configured"
    fi
}

remove_auto_startup() {
    print_step "Removing auto-startup configuration..."

    local user_home=$(eval echo "~$TARGET_USER")
    local profile_file="$user_home/.bash_profile"

    if [[ -f "$profile_file" ]]; then
        # Check if it contains our auto-startup
        if grep -q "DOOMSDAY_STARTED" "$profile_file" 2>/dev/null; then
            # Look for backup
            local latest_backup=$(ls -t "$profile_file.backup."* 2>/dev/null | head -n1)
            if [[ -n "$latest_backup" ]]; then
                mv "$latest_backup" "$profile_file"
                chown "$TARGET_USER:$(id -gn "$TARGET_USER")" "$profile_file"
                print_success "Restored .bash_profile from backup"
            else
                rm -f "$profile_file"
                print_success "Removed .bash_profile (no backup found)"
            fi
        else
            print_info ".bash_profile does not contain Doomsday auto-startup"
        fi
    else
        print_info "No .bash_profile found"
    fi
}

remove_cache() {
    print_step "Removing user cache..."

    local user_home=$(eval echo "~$TARGET_USER")
    local cache_dir="$user_home/.cache/doomsday"

    if [[ -d "$cache_dir" ]]; then
        rm -rf "$cache_dir"
        print_success "Removed: $cache_dir"
    else
        print_info "Cache not found: $cache_dir"
    fi

    # Also check for logs
    local log_dir="$user_home/.local/share/doomsday"
    if [[ -d "$log_dir" ]]; then
        rm -rf "$log_dir"
        print_success "Removed: $log_dir"
    fi
}

# ============================================================================
# Summary
# ============================================================================

print_summary() {
    echo ""
    echo -e "${GREEN}════════════════════════════════════════════════════════════${NC}"
    echo -e "${GREEN}          Uninstallation Complete!${NC}"
    echo -e "${GREEN}════════════════════════════════════════════════════════════${NC}"
    echo ""

    if [[ "$KEEP_DATA" == true ]]; then
        echo -e "${YELLOW}Note: Data directory preserved at: $DATA_DIR${NC}"
        echo "      Remove manually with: sudo rm -rf $DATA_DIR"
    fi
    echo ""
}

# ============================================================================
# Main
# ============================================================================

main() {
    echo ""
    echo -e "${CYAN}Doomsday OS Uninstaller${NC}"
    echo ""

    parse_args "$@"
    check_root

    echo "This will remove Doomsday OS from your system."
    echo ""
    echo "  Binaries: $PREFIX/bin/doomsday, $PREFIX/bin/doomsday-boot"
    if [[ "$KEEP_DATA" != true ]]; then
        echo "  Data:     $DATA_DIR"
    fi
    echo ""
    read -p "Continue? [y/N] " -n 1 -r
    echo ""

    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        echo "Cancelled."
        exit 0
    fi

    echo ""

    remove_binaries
    remove_autologin
    remove_auto_startup
    remove_data
    remove_cache

    print_summary
}

main "$@"
