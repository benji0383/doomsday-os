#!/bin/bash
# Wrapper script to run ingest.py with GPU support
# Sets up LD_LIBRARY_PATH for NVIDIA CUDA libraries installed via pip

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="$SCRIPT_DIR/.venv"

# Find all nvidia lib directories and add to LD_LIBRARY_PATH
NVIDIA_LIBS=$(find "$VENV_DIR/lib/python3.12/site-packages/nvidia" -name "lib" -type d 2>/dev/null | tr '\n' ':')
export LD_LIBRARY_PATH="${NVIDIA_LIBS}${LD_LIBRARY_PATH}"

# Run the ingestion script with all arguments using the venv Python
exec "$VENV_DIR/bin/python" "$SCRIPT_DIR/ingest.py" "$@"
