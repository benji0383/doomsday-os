#!/bin/bash
# ============================================================================
# Doomsday OS - ISO Builder
# ============================================================================
#
# This script creates a bootable Fedora Live ISO with Doomsday OS pre-installed.
# It uses livemedia-creator to build the ISO with custom kickstart configuration.
#
# Usage:
#   ./build-iso.sh <path-to-doomsday-folder>
#
# The doomsday folder must contain:
#   - doomsday              (the fat binary)
#   - doomsday-data.tar.zst (the data archive)
#
# Requirements:
#   - Fedora system (or compatible)
#   - livemedia-creator (lorax package)
#   - Root privileges (for livemedia-creator)
#
# ============================================================================

set -e

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
NC='\033[0m'
BOLD='\033[1m'

# Script directory
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Output directory
OUTPUT_DIR="${SCRIPT_DIR}/output"

# Default values
DOOMSDAY_FOLDER=""
FEDORA_RELEASE="41"
ARCH="x86_64"

# ============================================================================
# Helper Functions
# ============================================================================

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

usage() {
    cat << EOF
Usage: $0 <path-to-doomsday-folder> [OPTIONS]

Arguments:
  path-to-doomsday-folder  Path to folder containing doomsday binary and data

Options:
  -o, --output DIR         Output directory (default: ./output)
  -f, --fedora RELEASE     Fedora release to use (default: 41)
  -a, --arch ARCH          Architecture (default: x86_64)
  -h, --help               Show this help message

Example:
  $0 ../dist
  $0 /opt/doomsday --output /tmp/iso-build

EOF
}

# ============================================================================
# Argument Parsing
# ============================================================================

if [ $# -lt 1 ]; then
    usage
    exit 1
fi

DOOMSDAY_FOLDER="$1"
shift

while [[ $# -gt 0 ]]; do
    case $1 in
        -o|--output)
            OUTPUT_DIR="$2"
            shift 2
            ;;
        -f|--fedora)
            FEDORA_RELEASE="$2"
            shift 2
            ;;
        -a|--arch)
            ARCH="$2"
            shift 2
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            print_error "Unknown option: $1"
            ;;
    esac
done

# Resolve to absolute path
DOOMSDAY_FOLDER="$(cd "$DOOMSDAY_FOLDER" 2>/dev/null && pwd)" || print_error "Cannot access folder: $DOOMSDAY_FOLDER"

# ============================================================================
# Validation
# ============================================================================

print_step "Validating environment..."

# Check for root
if [ "$EUID" -ne 0 ]; then
    print_error "This script must be run as root (livemedia-creator requires root privileges)"
fi

# Check for required tools
if ! command -v livemedia-creator &> /dev/null; then
    print_error "livemedia-creator not found. Install with: dnf install lorax"
fi

if ! command -v ksflatten &> /dev/null; then
    print_error "ksflatten not found. Install with: dnf install pykickstart"
fi

print_success "Required tools found"

# Check doomsday folder
if [ ! -d "$DOOMSDAY_FOLDER" ]; then
    print_error "Folder not found: $DOOMSDAY_FOLDER"
fi

# Check for binary
if [ ! -f "$DOOMSDAY_FOLDER/doomsday" ]; then
    print_error "Doomsday binary not found: $DOOMSDAY_FOLDER/doomsday"
fi

# Check for data archive
if [ -f "$DOOMSDAY_FOLDER/doomsday-data.tar.zst" ]; then
    DATA_FILE="doomsday-data.tar.zst"
    print_success "Found data archive: $DATA_FILE"
elif [ -f "$DOOMSDAY_FOLDER/doomsday-data.tar" ]; then
    DATA_FILE="doomsday-data.tar"
    print_success "Found data archive: $DATA_FILE"
else
    print_error "Data archive not found. Need either:\n  - $DOOMSDAY_FOLDER/doomsday-data.tar.zst\n  - $DOOMSDAY_FOLDER/doomsday-data.tar"
fi

# Calculate sizes for ISO
BINARY_SIZE=$(du -sb "$DOOMSDAY_FOLDER/doomsday" | cut -f1)
DATA_SIZE=$(du -sb "$DOOMSDAY_FOLDER/$DATA_FILE" | cut -f1)
TOTAL_SIZE=$((BINARY_SIZE + DATA_SIZE))
TOTAL_SIZE_MB=$((TOTAL_SIZE / 1024 / 1024))

print_info "Binary size: $((BINARY_SIZE / 1024 / 1024)) MB"
print_info "Data size: $((DATA_SIZE / 1024 / 1024)) MB"
print_info "Total payload: ${TOTAL_SIZE_MB} MB"

# Ensure minimum ISO size (Fedora base + payload)
MIN_ISO_SIZE_MB=$((TOTAL_SIZE_MB + 2048))
print_info "Minimum ISO size needed: ${MIN_ISO_SIZE_MB} MB"

# ============================================================================
# Prepare Build Environment
# ============================================================================

print_step "Preparing build environment..."

# Create working directory (outside output dir since livemedia-creator requires result_dir to not exist)
WORK_DIR="${SCRIPT_DIR}/.work"
mkdir -p "$WORK_DIR"
mkdir -p "$WORK_DIR/lmc-tmp"

# Copy doomsday files to work directory
print_info "Copying Doomsday files..."
cp "$DOOMSDAY_FOLDER/doomsday" "$WORK_DIR/"
cp "$DOOMSDAY_FOLDER/$DATA_FILE" "$WORK_DIR/"

# Copy boot scripts
print_info "Copying boot scripts..."
mkdir -p "$WORK_DIR/boot-scripts"
cp -r "${SCRIPT_DIR}/../boot-script/"* "$WORK_DIR/boot-scripts/"

print_success "Build environment ready"

# ============================================================================
# Create Kickstart File
# ============================================================================

print_step "Generating kickstart file..."

KS_FILE="${WORK_DIR}/doomsday.ks"

cat > "$KS_FILE" << 'KICKSTART_EOF'
# Doomsday OS Live ISO Kickstart
# Auto-generated by build-iso.sh

# Use Fedora Everything repo for minimal base
url --url="https://download.fedoraproject.org/pub/fedora/linux/releases/41/Everything/x86_64/os/"
repo --name=fedora --mirrorlist=https://mirrors.fedoraproject.org/metalink?repo=fedora-41&arch=x86_64
repo --name=updates --mirrorlist=https://mirrors.fedoraproject.org/metalink?repo=updates-released-f41&arch=x86_64

# Language and keyboard
lang en_US.UTF-8
keyboard us
timezone UTC

# Root password - set to 'doomsday' for live environment
rootpw --plaintext doomsday

# Partitioning for live image
part / --fstype=ext4 --size=8192 --label=root

# Bootloader
bootloader --timeout=1

# Network
network --bootproto=dhcp --device=link --activate

# Services
services --enabled=NetworkManager,sshd

# Firewall - allow SSH but restrict otherwise
firewall --enabled --ssh

# Packages - minimal base + Doomsday requirements
%packages
@core
@standard
@hardware-support

# Live image support
dracut-live
livecd-tools

# Essential tools
tmux
bash
vim-minimal
nano
less
wget
curl
pv
zstd
tar

# System utilities
systemd
NetworkManager
openssh-server

# Hardware support
linux-firmware
kernel
kernel-modules

# Boot scripts dependencies
kbd

# X11 for potential GUI support
xorg-x11-server-Xorg
xorg-x11-drivers

%end

# Pre-installation script
%pre
# Nothing needed here for live image
%end

# Post-installation script
%post --nochroot

# Copy Doomsday files to the image
mkdir -p /mnt/sysimage/opt/doomsday
cp /run/install/repo/doomsday/* /mnt/sysimage/opt/doomsday/

# Copy boot scripts
mkdir -p /mnt/sysimage/opt/doomsday/boot-scripts
cp /run/install/repo/boot-scripts/* /mnt/sysimage/opt/doomsday/boot-scripts/
chmod +x /mnt/sysimage/opt/doomsday/boot-scripts/*.sh

%end

%post

# ============================================================================
# Doomsday OS Post-Installation Configuration
# ============================================================================

# Set up auto-login for root on tty1
cat > /etc/systemd/system/getty@tty1.service.d/override.conf << 'EOF'
[Service]
ExecStart=
ExecStart=-/sbin/agetty --autologin root --noclear %I $TERM
EOF

mkdir -p /etc/systemd/system/getty@tty1.service.d

# Create the override file
mkdir -p /etc/systemd/system/getty@tty1.service.d
cat > /etc/systemd/system/getty@tty1.service.d/override.conf << 'EOF'
[Service]
ExecStart=
ExecStart=-/sbin/agetty --autologin root --noclear %I $TERM
Type=simple
EOF

# Enable the service
systemctl enable getty@tty1.service

# ============================================================================
# Auto-start Doomsday on boot
# ============================================================================

# Create systemd service for Doomsday boot
cat > /etc/systemd/system/doomsday-boot.service << 'EOF'
[Unit]
Description=Doomsday OS Boot Script
After=getty@tty1.service
After=network.target
Conflicts=getty@tty1.service

[Service]
Type=simple
ExecStart=/opt/doomsday/boot-scripts/boot.sh /opt/doomsday
StandardInput=tty
StandardOutput=tty
TTYPath=/dev/tty1
TTYReset=yes
TTYVHangup=yes
KillMode=process
IgnoreSIGPIPE=no
SendSIGHUP=yes

[Install]
WantedBy=multi-user.target
EOF

# Enable the service
systemctl enable doomsday-boot.service

# ============================================================================
# Environment Configuration
# ============================================================================

# Set up root environment
cat >> /root/.bash_profile << 'EOF'

# Doomsday OS Environment
export DOOMSDAY_ROOT=/opt/doomsday
export PATH=$PATH:/opt/doomsday
EOF

# Create a welcome message
cat > /etc/profile.d/doomsday.sh << 'EOF'
#!/bin/bash
if [ -f /opt/doomsday/doomsday ]; then
    echo ""
    echo "========================================"
    echo "  Doomsday OS - AI Agents for the End of the World"
    echo "========================================"
    echo ""
    echo "  Binary: /opt/doomsday/doomsday"
    echo "  Data:   /opt/doomsday/data"
    echo ""
    echo "  The system will auto-start in a few seconds..."
    echo "========================================"
    echo ""
fi
EOF

chmod +x /etc/profile.d/doomsday.sh

# ============================================================================
# Cleanup
# ============================================================================

# Remove unnecessary packages to reduce size
dnf remove -y \
    firewalld \
    || true

# Clean up
dnf clean all
rm -rf /var/cache/dnf/*
rm -rf /tmp/*

# ============================================================================
# Final Configuration
# ============================================================================

# Set hostname
echo "doomsday-os" > /etc/hostname

# Create issue file
cat > /etc/issue << 'EOF'

    ____                                    __           
   / __ \____  ____  ____ ___  _____  ____/ /___ ___  __
  / / / / __ \/ __ \/ __ `__ \/ ___/ / __  / __ `/ / / /
 / /_/ / /_/ / /_/ / / / / / (__  ) / /_/ / /_/ / /_/ / 
/_____/\____/\____/_/ /_/ /_/____/  \__,_/\__,_/\__, /  
                                               /____/   

           AI Agents for the End of the World

    Doomsday OS Live Environment
    Auto-login enabled for root
    
EOF

%end
KICKSTART_EOF

# Update the kickstart with actual Fedora release
sed -i "s/41/${FEDORA_RELEASE}/g" "$KS_FILE"
sed -i "s/x86_64/${ARCH}/g" "$KS_FILE"

print_success "Kickstart file created: $KS_FILE"

# ============================================================================
# Flatten Kickstart
# ============================================================================

print_step "Flattening kickstart..."

FLAT_KS="${WORK_DIR}/doomsday-flat.ks"
ksflatten -c "$KS_FILE" -o "$FLAT_KS"

print_success "Flattened kickstart: $FLAT_KS"

# ============================================================================
# Build ISO with livemedia-creator
# ============================================================================

print_step "Building ISO with livemedia-creator..."
print_info "This may take 30-60 minutes depending on your system and internet speed"
print_info "Output directory: $OUTPUT_DIR"

# Clean up any previous attempts
rm -rf /var/tmp/lmc-*

# ============================================================================
# CRITICAL: Isolate from host repos
# ============================================================================
# livemedia-creator with --no-virt uses unshare but still reads /etc/yum.repos.d
# from the host. If the host has different repos (e.g., F43 while building F41),
# this causes package version conflicts. We temporarily disable non-standard repos.

print_step "Isolating from host repository configuration..."

REPOS_BACKUP_DIR="${WORK_DIR}/repos-backup"
mkdir -p "$REPOS_BACKUP_DIR"

# Move non-standard repos to backup (keep only fedora, fedora-updates, fedora-cisco-openh264)
STANDARD_REPOS="fedora.repo fedora-updates.repo fedora-cisco-openh264.repo fedora-updates-archive.repo fedora-updates-testing.repo"

for repo_file in /etc/yum.repos.d/*.repo; do
    if [ -f "$repo_file" ]; then
        repo_name=$(basename "$repo_file")
        is_standard=false
        for std in $STANDARD_REPOS; do
            if [ "$repo_name" = "$std" ]; then
                is_standard=true
                break
            fi
        done
        if [ "$is_standard" = false ]; then
            print_info "Temporarily disabling: $repo_name"
            mv "$repo_file" "$REPOS_BACKUP_DIR/"
        fi
    fi
done

# Cleanup function to restore repos
cleanup_repos() {
    print_step "Restoring host repository configuration..."
    if [ -d "$REPOS_BACKUP_DIR" ]; then
        for repo_file in "$REPOS_BACKUP_DIR"/*.repo; do
            if [ -f "$repo_file" ]; then
                mv "$repo_file" /etc/yum.repos.d/
            fi
        done
        rm -rf "$REPOS_BACKUP_DIR"
    fi
    print_success "Host repos restored"
}

# Set trap to restore repos on exit (success or failure)
trap cleanup_repos EXIT

# Clear any cached dnf metadata that might reference disabled repos
print_info "Clearing dnf cache to avoid stale metadata..."
dnf clean all &>/dev/null || true
rm -rf /tmp/dnf.cache 2>/dev/null || true

print_success "Host repos isolated for clean build"

# Check SELinux status
if command -v getenforce &> /dev/null; then
    SELINUX_STATUS=$(getenforce)
    if [ "$SELINUX_STATUS" = "Enforcing" ]; then
        print_error "SELinux is in Enforcing mode. livemedia-creator requires Permissive or Disabled mode.\n\nPlease run: sudo setenforce 0\n"
    fi
fi

# Clean output directory (livemedia-creator requires result_dir to NOT exist)
if [ -d "$OUTPUT_DIR" ]; then
    print_info "Cleaning output directory..."
    rm -rf "$OUTPUT_DIR"
fi

# Store build log in work directory during build, move later
BUILD_LOG="${WORK_DIR}/build.log"

# Run livemedia-creator
livemedia-creator \
    --ks "$FLAT_KS" \
    --no-virt \
    --make-iso \
    --iso-only \
    --iso-name "doomsday-os-live.iso" \
    --project "Doomsday OS" \
    --releasever "${FEDORA_RELEASE}" \
    --volid "DOOMSDAY-OS" \
    --tmp "${WORK_DIR}/lmc-tmp" \
    --logfile "${WORK_DIR}/livemedia-creator.log" \
    --resultdir "$OUTPUT_DIR" \
    2>&1 | tee "$BUILD_LOG"

# Move logs to output directory
if [ -d "$OUTPUT_DIR" ]; then
    cp "${WORK_DIR}/build.log" "${OUTPUT_DIR}/" 2>/dev/null || true
    cp "${WORK_DIR}/livemedia-creator.log" "${OUTPUT_DIR}/" 2>/dev/null || true
fi

# Check if ISO was created
ISO_PATH="${OUTPUT_DIR}/doomsday-os-live.iso"

if [ -f "$ISO_PATH" ]; then
    ISO_SIZE=$(du -h "$ISO_PATH" | cut -f1)
    print_success "ISO created successfully!"
    print_info "Location: $ISO_PATH"
    print_info "Size: $ISO_SIZE"
else
    print_error "ISO creation failed. Check logs at: ${OUTPUT_DIR}/livemedia-creator.log"
fi

# ============================================================================
# Cleanup
# ============================================================================

print_step "Cleaning up..."

# Remove work directory (keep logs)
rm -rf "$WORK_DIR"

# Clean up livemedia-creator temp files
rm -rf /var/tmp/lmc-*

print_success "Cleanup complete"

# ============================================================================
# Summary
# ============================================================================

echo ""
echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}  ISO Build Complete!${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""
echo "  ISO File:     $ISO_PATH"
echo "  Size:         $ISO_SIZE"
echo "  Output Dir:   $OUTPUT_DIR"
echo ""
echo "  To test with QEMU:"
echo "    qemu-system-x86_64 -m 4096 -cdrom $ISO_PATH"
echo ""
echo "  To write to USB:"
echo "    sudo dd if=$ISO_PATH of=/dev/sdX bs=4M status=progress"
echo ""
echo -e "${GREEN}========================================${NC}"
