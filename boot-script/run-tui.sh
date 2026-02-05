#!/bin/bash
# ============================================================================
# Doomsday TUI Runner with Warmup
# ============================================================================
#
# This script waits for all services to be ready before launching the TUI.
# It provides visual feedback during the warmup process.
#
# Usage:
#   ./run-tui.sh <doomsday-binary> <data-archive>
#
# The script will:
#   1. Wait for the API server to be ready (port 8000)
#   2. Wait for Ollama to be ready (port 11434)
#   3. Warm up the model by loading it
#   4. Launch the TUI
#
# ============================================================================

# Don't exit on error - we want to handle failures gracefully
set +e

# Set up logging (simple approach that works everywhere)
LOG_DIR="/var/log/doomsday"
mkdir -p "$LOG_DIR" 2>/dev/null || true
TUI_LOG="$LOG_DIR/run-tui.log"

# Simple logging function
log() {
    echo "$(date '+%Y-%m-%d %H:%M:%S') - $1" >> "$TUI_LOG" 2>/dev/null || true
}

log "========================================"
log "TUI Runner Started"
log "========================================"

# Error handler - don't exit on read errors
cleanup_on_error() {
    local exit_code=$?
    echo ""
    log "TUI RUNNER FAILED with exit code: $exit_code"
    echo "========================================"
    echo "TUI RUNNER FAILED with exit code: $exit_code"
    echo "Time: $(date)"
    echo "Log saved to: $TUI_LOG"
    echo "========================================"
    echo ""
    echo "Press Enter to exit..."
    read -r || true
    exit $exit_code
}

trap cleanup_on_error ERR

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

# Spinner characters
SPINNER='⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏'

# ============================================================================
# Arguments
# ============================================================================

BINARY="$1"
DATA_ARCHIVE="$2"

if [ -z "$BINARY" ] || [ -z "$DATA_ARCHIVE" ]; then
    echo "Usage: $0 <doomsday-binary> <data-archive>"
    exit 1
fi

# ============================================================================
# Configuration
# ============================================================================

API_URL="http://localhost:8000"
OLLAMA_URL="http://localhost:11434"
MAX_WAIT_SECONDS=120
CHECK_INTERVAL=1

# ============================================================================
# Helper Functions
# ============================================================================

spin() {
    local pid=$1
    local msg=$2
    local i=0
    local n=${#SPINNER}
    
    while kill -0 "$pid" 2>/dev/null; do
        printf "\r${CYAN}${SPINNER:i++%n:1}${NC} ${msg}"
        sleep 0.1
    done
    printf "\r"
}

print_status() {
    local status=$1
    local msg=$2
    
    case $status in
        "wait")
            echo -e "${YELLOW}[WAIT]${NC} $msg"
            ;;
        "ok")
            echo -e "${GREEN}[ OK ]${NC} $msg"
            ;;
        "fail")
            echo -e "${RED}[FAIL]${NC} $msg"
            ;;
        "info")
            echo -e "${BLUE}[INFO]${NC} $msg"
            ;;
    esac
}

wait_for_endpoint() {
    local url=$1
    local name=$2
    local timeout=$3
    local elapsed=0
    
    while [ $elapsed -lt $timeout ]; do
        if curl -s -o /dev/null -w "%{http_code}" "$url" 2>/dev/null | grep -q "200\|404"; then
            return 0
        fi
        
        # Show spinner
        local spin_char="${SPINNER:elapsed%${#SPINNER}:1}"
        printf "\r${CYAN}${spin_char}${NC} Waiting for ${BOLD}$name${NC}... (${elapsed}s)"
        
        sleep $CHECK_INTERVAL
        elapsed=$((elapsed + CHECK_INTERVAL))
    done
    
    printf "\r"
    return 1
}

draw_box() {
    local title="$1"
    local width=50
    
    echo -e "${CYAN}┌$(printf '─%.0s' $(seq 1 $((width-2))))┐${NC}"
    printf "${CYAN}│${NC} ${BOLD}%-$((width-4))s${NC} ${CYAN}│${NC}\n" "$title"
    echo -e "${CYAN}└$(printf '─%.0s' $(seq 1 $((width-2))))┘${NC}"
}

# ============================================================================
# Main Warmup Sequence
# ============================================================================

clear

echo ""
draw_box "DOOMSDAY WARMUP"
echo ""

# Step 1: Wait for API server
print_status "wait" "API Server (port 8000)..."

if wait_for_endpoint "$API_URL/api/health" "API Server" $MAX_WAIT_SECONDS; then
    print_status "ok" "API Server is ready"
else
    print_status "fail" "API Server failed to start (timeout: ${MAX_WAIT_SECONDS}s)"
    echo ""
    echo -e "${YELLOW}The server might still be starting. Check the bottom pane for errors.${NC}"
    echo -e "${DIM}Press Enter to try launching TUI anyway, or Ctrl+C to abort...${NC}"
    read -r || true
fi

# Step 2: Wait for Ollama
print_status "wait" "Ollama (port 11434)..."

if wait_for_endpoint "$OLLAMA_URL/api/tags" "Ollama" $MAX_WAIT_SECONDS; then
    print_status "ok" "Ollama is ready"
else
    print_status "fail" "Ollama failed to start (timeout: ${MAX_WAIT_SECONDS}s)"
    echo ""
    echo -e "${YELLOW}Ollama might still be loading. Check the bottom pane for errors.${NC}"
    echo -e "${DIM}Press Enter to try launching TUI anyway, or Ctrl+C to abort...${NC}"
    read -r || true
fi

# Step 3: Warm up the model (optional but makes first query faster)
print_status "info" "Warming up model..."

# Get the list of models from Ollama
MODELS=$(curl -s "$OLLAMA_URL/api/tags" 2>/dev/null | grep -o '"name":"[^"]*"' | head -1 | cut -d'"' -f4)

if [ -n "$MODELS" ]; then
    print_status "ok" "Model available: $MODELS"
    
    # Send a simple prompt to load the model into memory
    # This makes the first real query much faster
    printf "${CYAN}⠋${NC} Loading model into memory..."
    
    # Fire a simple generation to warm up (with timeout)
    WARMUP_RESPONSE=$(timeout 60 curl -s -X POST "$OLLAMA_URL/api/generate" \
        -H "Content-Type: application/json" \
        -d "{\"model\": \"$MODELS\", \"prompt\": \"Hi\", \"stream\": false}" 2>/dev/null || true)
    
    if [ -n "$WARMUP_RESPONSE" ]; then
        printf "\r${GREEN}[ OK ]${NC} Model loaded and ready         \n"
    else
        printf "\r${YELLOW}[WARN]${NC} Model warmup timed out (will load on first query)\n"
    fi
else
    print_status "info" "No models detected yet (will be discovered on first query)"
fi

# Step 4: Launch TUI
echo ""
draw_box "LAUNCHING TUI"
echo ""
print_status "info" "Starting Doomsday TUI..."
echo ""
sleep 1

# Clear screen and launch TUI
clear
exec "$BINARY" tui --api "$API_URL"
