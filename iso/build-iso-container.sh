#!/bin/bash
# ============================================================================
# Doomsday OS - Quick ISO Builder (Using Docker/Podman)
# ============================================================================
#
# Alternative build script that uses a container to build the ISO.
# This is useful if you don't want to install livemedia-creator on your host.
#
# Usage:
#   ./build-iso-container.sh <path-to-doomsday-folder>
#
# Requirements:
#   - Docker or Podman
#   - Rootless container support (recommended)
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

# Container settings
CONTAINER_ENGINE="${CONTAINER_ENGINE:-podman}"
FEDORA_RELEASE="42"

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
  -e, --engine ENGINE      Container engine: podman or docker (default: podman)
  -h, --help               Show this help message

Example:
  $0 ../dist
  $0 /opt/doomsday --engine docker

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
        -e|--engine)
            CONTAINER_ENGINE="$2"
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

# Check container engine
if [ "$CONTAINER_ENGINE" = "podman" ]; then
    if ! command -v podman &> /dev/null; then
        print_warn "Podman not found, trying Docker..."
        CONTAINER_ENGINE="docker"
    fi
fi

if ! command -v "$CONTAINER_ENGINE" &> /dev/null; then
    print_error "$CONTAINER_ENGINE not found. Please install podman or docker."
fi

print_success "Using container engine: $CONTAINER_ENGINE"

# Check if running as root (required for loop device access in livemedia-creator)
if [ "$EUID" -ne 0 ] && [ "$CONTAINER_ENGINE" = "podman" ]; then
    print_warn "livemedia-creator requires loop device access which needs root privileges"
    print_info "Re-running with sudo..."
    exec sudo "$0" "$DOOMSDAY_FOLDER" "${@}"
fi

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

# ============================================================================
# Create Containerfile/Dockerfile
# ============================================================================

print_step "Creating build container..."

BUILD_DIR="${OUTPUT_DIR}/container-build"
mkdir -p "$BUILD_DIR"

# Create Containerfile
cat > "${BUILD_DIR}/Containerfile" << 'EOF'
FROM fedora:42

# Configure DNF for better reliability during install
RUN echo -e "max_parallel_downloads=3\nretries=10\ntimeout=60\nfastestmirror=True" >> /etc/dnf/dnf.conf

# Install required packages (including EFI boot support)
RUN dnf install -y \
    lorax \
    pykickstart \
    anaconda-tui \
    kernel \
    kernel-modules \
    systemd \
    shim-x64 \
    grub2-efi-x64 \
    grub2-efi-x64-cdboot \
    efibootmgr \
    && dnf clean all

# Create build directory
RUN mkdir -p /build

WORKDIR /build

# Copy build script
COPY build-in-container.sh /build/
RUN chmod +x /build/build-in-container.sh

# Default command
CMD ["/build/build-in-container.sh"]
EOF

# Create the in-container build script
cat > "${BUILD_DIR}/build-in-container.sh" << 'EOF'
#!/bin/bash
set -e

echo "Starting ISO build inside container..."

# Configure DNF for better reliability
cat >> /etc/dnf/dnf.conf << 'DNFCONF'
max_parallel_downloads=3
retries=10
timeout=60
fastestmirror=True
DNFCONF

# Copy files from mounted volume
cp /input/doomsday /build/
cp /input/doomsday-data.* /build/ 2>/dev/null || true
cp -r /input/boot-scripts /build/

# Create kickstart
cat > /build/doomsday.ks << 'KICKSTART'
# Use metalink for better mirror selection and automatic failover
url --metalink=https://mirrors.fedoraproject.org/metalink?repo=fedora-42&arch=x86_64
repo --name=fedora --metalink=https://mirrors.fedoraproject.org/metalink?repo=fedora-42&arch=x86_64
repo --name=updates --metalink=https://mirrors.fedoraproject.org/metalink?repo=updates-released-f42&arch=x86_64

lang en_US.UTF-8
keyboard us
timezone UTC
rootpw --plaintext doomsday

part / --fstype=ext4 --size=8192 --label=root
bootloader --timeout=1
network --bootproto=dhcp --device=link --activate
services --enabled=NetworkManager

%packages --ignoremissing --instLangs=en
@core
@standard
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
systemd
NetworkManager
kbd
kernel
kernel-modules
linux-firmware
dracut-live
livecd-tools
fuse
fuse-libs
shim-x64
grub2-efi-x64
grub2-efi-x64-cdboot
efibootmgr
%end

%post --nochroot
mkdir -p /mnt/sysimage/opt/doomsday
cp /run/install/repo/doomsday /mnt/sysimage/opt/doomsday/
cp /run/install/repo/doomsday-data.* /mnt/sysimage/opt/doomsday/ 2>/dev/null || true
cp -r /run/install/repo/boot-scripts /mnt/sysimage/opt/doomsday/
chmod +x /mnt/sysimage/opt/doomsday/boot-scripts/*.sh
%end

%post
# Auto-login setup
mkdir -p /etc/systemd/system/getty@tty1.service.d
cat > /etc/systemd/system/getty@tty1.service.d/override.conf <> 'AUTOLOGIN'
[Service]
ExecStart=
ExecStart=-/sbin/agetty --autologin root --noclear %I $TERM
Type=simple
AUTOLOGIN

# Doomsday boot service
cat > /etc/systemd/system/doomsday-boot.service <> 'SERVICE'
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
SERVICE

systemctl enable doomsday-boot.service
systemctl enable getty@tty1.service

echo "doomsday-os" > /etc/hostname

cat > /etc/issue <> 'ISSUE'

    ____                                    __           
   / __ \____  ____  ____ ___  _____  ____/ /___ ___  __
  / / / / __ \/ __ \/ __ `__ \/ ___/ / __  / __ `/ / / /
 / /_/ / /_/ / /_/ / / / / / (__  ) / /_/ / /_/ / /_/ / 
/_____/\____/\____/_/ /_/ /_/____/  \__,_/\__,_/\__, /  
                                               /____/   

           AI Agents for the End of the World

    Doomsday OS Live Environment
    
ISSUE

dnf clean all
rm -rf /var/cache/dnf/*
%end
KICKSTART

# Flatten kickstart
ksflatten -c /build/doomsday.ks -o /build/doomsday-flat.ks

# Clean the output directory (livemedia-creator requires it to NOT exist)
rm -rf /output-base/iso-result

# Create tmp directory for livemedia-creator
mkdir -p /build/lmc-tmp

# Build ISO
livemedia-creator \
    --ks /build/doomsday-flat.ks \
    --no-virt \
    --make-iso \
    --iso-only \
    --iso-name "doomsday-os-live.iso" \
    --project "Doomsday OS" \
    --releasever "42" \
    --volid "DOOMSDAY-OS" \
    --tmp /build/lmc-tmp \
    --logfile /build/livemedia-creator.log \
    --resultdir /output-base/iso-result

echo "Build complete!"
EOF

chmod +x "${BUILD_DIR}/build-in-container.sh"

print_success "Container files created"

# ============================================================================
# Build Container Image
# ============================================================================

print_step "Building container image..."

$CONTAINER_ENGINE build \
    -t doomsday-iso-builder \
    -f "${BUILD_DIR}/Containerfile" \
    "$BUILD_DIR"

print_success "Container image built"

# ============================================================================
# Run Build in Container
# ============================================================================

print_step "Running ISO build in container..."
print_info "This may take 30-60 minutes depending on your system and internet speed"

# Prepare input directory
INPUT_DIR="${BUILD_DIR}/input"
mkdir -p "$INPUT_DIR"
cp "$DOOMSDAY_FOLDER/doomsday" "$INPUT_DIR/"
cp "$DOOMSDAY_FOLDER/$DATA_FILE" "$INPUT_DIR/" 2>/dev/null || true
cp -r "${SCRIPT_DIR}/../boot-script" "$INPUT_DIR/boot-scripts"

# Prepare output directory - livemedia-creator requires the resultdir to NOT exist
# So we use a subdirectory that we clean before each run
ISO_OUTPUT_DIR="${OUTPUT_DIR}/iso-result"
rm -rf "$ISO_OUTPUT_DIR"
mkdir -p "$ISO_OUTPUT_DIR"

# Run container
# Note: livemedia-creator needs access to loop devices for disk image creation
$CONTAINER_ENGINE run \
    --rm \
    --privileged \
    --cap-add=SYS_ADMIN \
    --cap-add=MKNOD \
    --device=/dev/loop-control \
    -v /dev:/dev \
    -v "$INPUT_DIR:/input:ro" \
    -v "$OUTPUT_DIR:/output-base" \
    doomsday-iso-builder

# Check if ISO was created
ISO_PATH="${ISO_OUTPUT_DIR}/doomsday-os-live.iso"

if [ -f "$ISO_PATH" ]; then
    ISO_SIZE=$(du -h "$ISO_PATH" | cut -f1)
    print_success "ISO created successfully!"
    print_info "Location: $ISO_PATH"
    print_info "Size: $ISO_SIZE"
else
    print_error "ISO creation failed. Check logs at: ${ISO_OUTPUT_DIR}/livemedia-creator.log"
fi

# ============================================================================
# Cleanup
# ============================================================================

print_step "Cleaning up..."

# Remove build directory
rm -rf "$BUILD_DIR"

# Remove container image (optional)
read -p "Remove container image? [y/N] " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    $CONTAINER_ENGINE rmi doomsday-iso-builder
    print_success "Container image removed"
fi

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
