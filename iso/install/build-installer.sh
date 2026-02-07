#!/bin/bash
# ============================================================================
# Doomsday OS - Fedora Installer ISO Builder
# ============================================================================
#
# This script creates a custom Fedora installer ISO that includes Doomsday OS.
# It takes a base Fedora ISO and injects:
#   - A Kickstart file for automated installation
#   - The doomsday binary and data pack
#   - The install.sh script that runs post-installation
#
# Requirements:
#   - lorax package (provides mkksiso)
#   - A Fedora ISO to use as base
#   - The doomsday dist folder (binary + data pack)
#
# Usage:
#   ./build-installer.sh --dist /path/to/dist --base /path/to/fedora.iso
#
# ============================================================================

set -e

# ============================================================================
# Configuration
# ============================================================================

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"

DIST_PATH=""
BASE_ISO=""
OUTPUT_DIR="$SCRIPT_DIR/output"
VOLUME_LABEL="DoomsdayOS"

# ============================================================================
# Colors
# ============================================================================

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
NC='\033[0m'
BOLD='\033[1m'

# ============================================================================
# Output Functions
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

             Custom Fedora Installer ISO Builder

EOF
    echo -e "${NC}"
}

print_step() {
    echo ""
    echo -e "${CYAN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
    echo -e "${CYAN}>>>${NC} ${BOLD}$1${NC}"
    echo -e "${CYAN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
}

print_success() {
    echo -e "${GREEN}[✓]${NC} $1"
}

print_error() {
    echo -e "${RED}[✗]${NC} $1" >&2
}

print_warn() {
    echo -e "${YELLOW}[!]${NC} $1"
}

print_info() {
    echo -e "${BLUE}[i]${NC} $1"
}

die() {
    print_error "$1"
    exit 1
}

# ============================================================================
# Help
# ============================================================================

show_help() {
    cat << 'EOF'
Doomsday OS - Fedora Installer ISO Builder

Creates a custom Fedora installer ISO that automatically installs Doomsday OS
as part of the post-installation process.

USAGE:
    ./build-installer.sh --dist <path> --base <iso> [OPTIONS]

REQUIRED:
    --dist <path>       Path to dist folder containing:
                          - doomsday (fat binary)
                          - doomsday-data.tar or doomsday-data.tar.zst

    --base <iso>        Path to base Fedora ISO to customize
                        (e.g., Fedora-Server-dvd-x86_64-41-1.4.iso)

OPTIONS:
    --output <path>     Output directory (default: ./output)
    --label <name>      Volume label for ISO (default: DoomsdayOS)
    --help              Show this help message

PREREQUISITES:
    - lorax package (provides mkksiso): sudo dnf install lorax
    - Root/sudo access for mounting ISO

EXAMPLES:
    # Basic usage
    ./build-installer.sh \
        --dist /home/user/doomsday-dist \
        --base /home/user/Fedora-Server-dvd-x86_64-41-1.4.iso

    # Custom output directory
    ./build-installer.sh \
        --dist ./dist \
        --base ./Fedora-Server.iso \
        --output /tmp/my-iso

OUTPUT:
    After successful build, you'll find:
      output/doomsday-installer.iso  - The custom installer ISO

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
            --base)
                BASE_ISO="$2"
                shift 2
                ;;
            --output)
                OUTPUT_DIR="$2"
                shift 2
                ;;
            --label)
                VOLUME_LABEL="$2"
                shift 2
                ;;
            --help|-h)
                show_help
                ;;
            *)
                die "Unknown option: $1. Use --help for usage."
                ;;
        esac
    done

    # Validate required arguments
    if [[ -z "$DIST_PATH" ]]; then
        die "Missing required argument: --dist <path>"
    fi

    if [[ -z "$BASE_ISO" ]]; then
        die "Missing required argument: --base <iso>"
    fi
}

# ============================================================================
# Validation
# ============================================================================

check_prerequisites() {
    print_step "Checking prerequisites"

    # Check for mkksiso (from lorax package)
    if ! command -v mkksiso &> /dev/null; then
        print_error "mkksiso not found. Install with: sudo dnf install lorax"
        die "Missing prerequisite: lorax package"
    fi
    print_success "mkksiso found"

    # Check for createrepo_c (needed to create a proper repo from downloaded RPMs)
    if ! command -v createrepo_c &> /dev/null; then
        print_error "createrepo_c not found. Install with: sudo dnf install createrepo_c"
        die "Missing prerequisite: createrepo_c"
    fi
    print_success "createrepo_c found"

    # Check for root/sudo access
    if [[ $EUID -ne 0 ]] && ! sudo -n true 2>/dev/null; then
        print_warn "This script may need sudo access for ISO operations"
        print_info "You may be prompted for your password"
    fi
    print_success "Sudo access available"
}

validate_inputs() {
    print_step "Validating inputs"

    # Validate dist folder
    if [[ ! -d "$DIST_PATH" ]]; then
        die "Dist folder not found: $DIST_PATH"
    fi
    DIST_PATH="$(cd "$DIST_PATH" && pwd)"
    print_success "Dist folder exists: $DIST_PATH"

    # Check for doomsday binary
    if [[ ! -f "$DIST_PATH/doomsday" ]]; then
        die "Doomsday binary not found: $DIST_PATH/doomsday"
    fi
    print_success "Found doomsday binary"

    # Check for data pack
    if [[ -f "$DIST_PATH/doomsday-data.tar.zst" ]]; then
        DATA_PACK="$DIST_PATH/doomsday-data.tar.zst"
        DATA_PACK_NAME="doomsday-data.tar.zst"
    elif [[ -f "$DIST_PATH/doomsday-data.tar" ]]; then
        DATA_PACK="$DIST_PATH/doomsday-data.tar"
        DATA_PACK_NAME="doomsday-data.tar"
    else
        die "Data pack not found. Expected doomsday-data.tar or doomsday-data.tar.zst in $DIST_PATH"
    fi
    DATA_PACK_SIZE=$(du -h "$DATA_PACK" | cut -f1)
    print_success "Found data pack: $DATA_PACK_NAME ($DATA_PACK_SIZE)"

    # Validate base ISO
    if [[ ! -f "$BASE_ISO" ]]; then
        die "Base ISO not found: $BASE_ISO"
    fi
    BASE_ISO="$(cd "$(dirname "$BASE_ISO")" && pwd)/$(basename "$BASE_ISO")"
    BASE_ISO_SIZE=$(du -h "$BASE_ISO" | cut -f1)
    print_success "Found base ISO: $(basename "$BASE_ISO") ($BASE_ISO_SIZE)"

    # Check install.sh exists
    INSTALL_SCRIPT="$PROJECT_ROOT/install/install.sh"
    if [[ ! -f "$INSTALL_SCRIPT" ]]; then
        die "Install script not found: $INSTALL_SCRIPT"
    fi
    print_success "Found install script"

    # Check boot-script exists
    BOOT_SCRIPT_DIR="$PROJECT_ROOT/boot-script"
    if [[ ! -d "$BOOT_SCRIPT_DIR" ]]; then
        die "Boot script directory not found: $BOOT_SCRIPT_DIR"
    fi
    print_success "Found boot scripts"

    echo ""
    print_info "Configuration:"
    print_info "  Dist folder:  $DIST_PATH"
    print_info "  Data pack:    $DATA_PACK_NAME ($DATA_PACK_SIZE)"
    print_info "  Base ISO:     $(basename "$BASE_ISO") ($BASE_ISO_SIZE)"
    print_info "  Output:       $OUTPUT_DIR"
    print_info "  Volume label: $VOLUME_LABEL"
}

# ============================================================================
# Build Functions
# ============================================================================

setup_build_dir() {
    print_step "Setting up build directory"

    BUILD_DIR="$OUTPUT_DIR/build"

    # Clean previous build
    if [[ -d "$BUILD_DIR" ]]; then
        print_info "Removing previous build directory..."
        rm -rf "$BUILD_DIR"
    fi

    mkdir -p "$BUILD_DIR"
    mkdir -p "$BUILD_DIR/doomsday-files"
    mkdir -p "$BUILD_DIR/doomsday-files/installer"
    mkdir -p "$OUTPUT_DIR"

    print_success "Build directory created: $BUILD_DIR"
}

download_runtime_rpms() {
    print_step "Downloading runtime RPMs for offline install"

    local rpms_dir="$BUILD_DIR/doomsday-files/rpms"
    mkdir -p "$rpms_dir"

    # Packages required at runtime that are NOT on the Fedora Server DVD
    # Including all dependencies explicitly to ensure offline installation works
    local packages=(
        "tmux"
        "libevent"
        "ncurses-libs"
        "libutempter"
        "systemd-libs"
    )

    print_info "Downloading packages: ${packages[*]}"
    print_info "This will download packages and their dependencies..."

    # Download each package with its dependencies
    for pkg in "${packages[@]}"; do
        print_info "Downloading $pkg..."
        dnf download \
            --destdir="$rpms_dir" \
            --resolve \
            "$pkg" 2>&1 || print_warn "Failed to download $pkg"
    done

    # Count downloaded RPMs
    local rpm_count=$(find "$rpms_dir" -name "*.rpm" | wc -l)
    if [[ $rpm_count -eq 0 ]]; then
        die "Failed to download any RPMs. Check network connectivity."
    fi

    # List what was downloaded
    echo "Downloaded RPMs:"
    find "$rpms_dir" -name "*.rpm" -printf "  - %f\n" | sort

    # Create proper repo metadata so Anaconda can install packages via %packages
    print_info "Creating repository metadata with createrepo_c..."
    createrepo_c "$rpms_dir" || die "Failed to create repo metadata"
    print_success "Repository metadata created"

    local rpms_size=$(du -sh "$rpms_dir" | cut -f1)
    print_success "Downloaded $rpm_count RPMs ($rpms_size) - repo ready"
}

copy_doomsday_files() {
    print_step "Copying Doomsday files"

    local files_dir="$BUILD_DIR/doomsday-files"

    # Copy doomsday binary
    print_info "Copying doomsday binary..."
    cp "$DIST_PATH/doomsday" "$files_dir/"
    chmod +x "$files_dir/doomsday"
    print_success "Copied doomsday binary"

    # Copy data pack
    print_info "Copying data pack (this may take a while)..."
    cp "$DATA_PACK" "$files_dir/"
    print_success "Copied data pack: $DATA_PACK_NAME"

    # Copy install script and related files
    print_info "Copying installer scripts..."
    cp "$PROJECT_ROOT/install/install.sh" "$files_dir/installer/"
    cp "$PROJECT_ROOT/install/uninstall.sh" "$files_dir/installer/" 2>/dev/null || true
    chmod +x "$files_dir/installer/"*.sh
    print_success "Copied installer scripts"

    # Copy boot scripts
    print_info "Copying boot scripts..."
    cp -r "$PROJECT_ROOT/boot-script" "$files_dir/"
    chmod +x "$files_dir/boot-script/"*.sh
    print_success "Copied boot scripts"

    # Calculate total size
    local total_size=$(du -sh "$files_dir" | cut -f1)
    print_info "Total Doomsday files size: $total_size"
}

generate_kickstart() {
    print_step "Generating Kickstart file"

    local ks_template="$SCRIPT_DIR/doomsday.ks.template"
    local ks_output="$BUILD_DIR/doomsday.ks"

    if [[ ! -f "$ks_template" ]]; then
        die "Kickstart template not found: $ks_template"
    fi

    # Generate kickstart from template
    sed "s/{{DATA_PACK_NAME}}/$DATA_PACK_NAME/g" "$ks_template" > "$ks_output"

    print_success "Generated Kickstart file: $ks_output"
    print_info "Data pack name in Kickstart: $DATA_PACK_NAME"
}

build_iso() {
    print_step "Building custom installer ISO"

    local output_iso="$OUTPUT_DIR/doomsday-installer.iso"
    local ks_file="$BUILD_DIR/doomsday.ks"
    local files_dir="$BUILD_DIR/doomsday-files"

    # Remove existing output ISO
    if [[ -f "$output_iso" ]]; then
        rm -f "$output_iso"
    fi

    print_info "This may take several minutes..."
    print_info "Using mkksiso to inject Kickstart and files into ISO..."

    # mkksiso command to add kickstart and files to ISO
    # --ks: Add kickstart file
    # --add: Add directory to ISO (will be at /doomsday-files on the ISO)
    # The kickstart will be automatically loaded by the installer

    # Note: mkksiso needs to be run with sudo for ISO manipulation
    sudo mkksiso \
        --ks "$ks_file" \
        --add "$files_dir" \
        "$BASE_ISO" \
        "$output_iso"

    # Fix ownership of output
    if [[ -n "$SUDO_USER" ]]; then
        sudo chown "$SUDO_USER:$(id -gn "$SUDO_USER")" "$output_iso"
    elif [[ $EUID -eq 0 ]] && [[ -n "${USER:-}" ]]; then
        chown "$USER:$(id -gn "$USER")" "$output_iso" 2>/dev/null || true
    fi

    if [[ ! -f "$output_iso" ]]; then
        die "ISO creation failed - output file not found"
    fi

    local iso_size=$(du -h "$output_iso" | cut -f1)
    print_success "Custom installer ISO created: $output_iso ($iso_size)"
}

# ============================================================================
# Summary
# ============================================================================

print_summary() {
    echo ""
    echo -e "${GREEN}════════════════════════════════════════════════════════════${NC}"
    echo -e "${GREEN}         Doomsday Installer ISO Build Complete!${NC}"
    echo -e "${GREEN}════════════════════════════════════════════════════════════${NC}"
    echo ""

    local output_iso="$OUTPUT_DIR/doomsday-installer.iso"
    local iso_size=$(du -h "$output_iso" | cut -f1)

    echo -e "${BOLD}Output:${NC}"
    echo "  ISO file: $output_iso"
    echo "  Size:     $iso_size"
    echo ""

    echo -e "${BOLD}Next steps:${NC}"
    echo "  1. Write the ISO to a USB drive:"
    echo "     sudo dd if=$output_iso of=/dev/sdX bs=4M status=progress"
    echo ""
    echo "  2. Boot target machine from the USB drive"
    echo ""
    echo "  3. The installer will:"
    echo "     - Install Fedora with standard partitioning"
    echo "     - Install Doomsday OS components"
    echo "     - Configure autologin and auto-startup"
    echo ""

    echo -e "${YELLOW}Note:${NC} The Kickstart file uses default partitioning."
    echo "      For custom disk layouts, edit: $SCRIPT_DIR/doomsday.ks.template"
    echo ""

    echo -e "${BOLD}Installation credentials:${NC}"
    echo "  Username: doomsday"
    echo "  Password: doomsday"
    echo "  (User has sudo access - change password after first login!)"
    echo ""
}

# ============================================================================
# Main
# ============================================================================

main() {
    print_banner

    parse_args "$@"
    check_prerequisites
    validate_inputs

    setup_build_dir
    download_runtime_rpms
    copy_doomsday_files
    generate_kickstart
    build_iso

    print_summary
}

main "$@"
