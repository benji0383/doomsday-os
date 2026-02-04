#!/bin/bash
# ============================================================================
# Doomsday OS - Test ISO Script
# ============================================================================
#
# Quick script to test the built ISO using QEMU/KVM
#
# Usage:
#   ./test-iso.sh [path-to-iso]
#
# ============================================================================

set -e

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'
BOLD='\033[1m'

# Script directory
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Default ISO path
ISO_PATH="${1:-${SCRIPT_DIR}/output/doomsday-os-live.iso}"

# VM Settings
VM_NAME="doomsday-test"
MEMORY="${DOOMSDAY_MEMORY:-4096}"  # Default 4GB, can override with env var
CPUS="${DOOMSDAY_CPUS:-2}"
DISK_SIZE="${DOOMSDAY_DISK:-20G}"

# ============================================================================
# Helper Functions
# ============================================================================

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
    exit 1
}

print_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

print_success() {
    echo -e "${GREEN}[OK]${NC} $1"
}

# ============================================================================
# Validation
# ============================================================================

# Check if ISO exists
if [ ! -f "$ISO_PATH" ]; then
    print_error "ISO not found: $ISO_PATH"
fi

print_success "Found ISO: $ISO_PATH"

# Check for QEMU
if command -v qemu-system-x86_64 &> /dev/null; then
    QEMU_CMD="qemu-system-x86_64"
    print_success "Found QEMU"
elif command -v qemu-kvm &> /dev/null; then
    QEMU_CMD="qemu-kvm"
    print_success "Found QEMU-KVM"
else
    print_error "QEMU not found. Install with: sudo dnf install qemu-system-x86"
fi

# Check for KVM support
KVM_ARGS=""
if [ -e /dev/kvm ] && [ -r /dev/kvm ] && [ -w /dev/kvm ]; then
    KVM_ARGS="-enable-kvm"
    print_success "KVM acceleration available"
else
    print_info "KVM not available, using software emulation (slower)"
fi

# ============================================================================
# Create temporary disk
# ============================================================================

DISK_FILE="/tmp/${VM_NAME}-disk.qcow2"

if [ ! -f "$DISK_FILE" ]; then
    print_info "Creating temporary disk: $DISK_FILE"
    qemu-img create -f qcow2 "$DISK_FILE" "$DISK_SIZE"
fi

# ============================================================================
# Run VM
# ============================================================================

print_info "Starting VM with:"
print_info "  Memory: ${MEMORY}MB"
print_info "  CPUs: $CPUS"
print_info "  Disk: $DISK_FILE"
print_info ""
print_info "Press Ctrl+A then X to quit QEMU monitor"
print_info ""

# Run QEMU
$QEMU_CMD \
    $KVM_ARGS \
    -m "$MEMORY" \
    -smp "$CPUS" \
    -cdrom "$ISO_PATH" \
    -drive file="$DISK_FILE",format=qcow2,if=virtio \
    -boot d \
    -netdev user,id=net0 -device virtio-net-pci,netdev=net0 \
    -display gtk \
    -vga std \
    -device intel-hda -device hda-duplex \
    -name "$VM_NAME" \
    "$@"

print_success "VM session ended"
