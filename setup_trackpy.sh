#!/bin/bash
# setup_trackpy.sh
# Setup trackpy package tracking in an existing project
# Assumes track.py is already in the project root

set -e  # Exit on error

# Colors for output
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

echo -e "${BLUE}=====================================${NC}"
echo -e "${BLUE}  trackpy - Setup${NC}"
echo -e "${BLUE}=====================================${NC}"
echo ""

# Work in current directory
PROJECT_DIR="$(pwd)"
echo "Setting up trackpy in: $PROJECT_DIR"
echo ""

# Check if track.py exists in root
if [ ! -f "track.py" ]; then
    echo -e "${RED}✗ Error: track.py not found in current directory${NC}"
    echo ""
    echo "Please ensure track.py is in the project root before running setup."
    echo "Copy track.py here first, then run this script again."
    exit 1
fi

echo -e "${GREEN}✓${NC} Found track.py in project root"

# Create py_tools directory
if [ ! -d "py_tools" ]; then
    echo -e "${GREEN}✓${NC} Creating py_tools/ directory"
    mkdir -p py_tools
else
    echo -e "${YELLOW}!${NC} py_tools/ directory already exists"
fi

# Move/copy track.py to py_tools if not already there
if [ ! -f "py_tools/track.py" ]; then
    echo -e "${GREEN}✓${NC} Moving track.py to py_tools/"
    mv track.py py_tools/
else
    echo -e "${YELLOW}!${NC} py_tools/track.py already exists"
    # Remove the root copy if it exists
    if [ -f "track.py" ]; then
        echo "   Removing duplicate track.py from root"
        rm track.py
    fi
fi

# Create python_libs directory
if [ ! -d "python_libs" ]; then
    echo -e "${GREEN}✓${NC} Creating python_libs/ directory"
    mkdir -p python_libs
else
    echo -e "${YELLOW}!${NC} python_libs/ directory already exists"
fi

# Create trackpy_startup.py
if [ ! -f "py_tools/trackpy_startup.py" ]; then
    echo -e "${GREEN}✓${NC} Creating py_tools/trackpy_startup.py"
    cat > py_tools/trackpy_startup.py << 'EOF'
#!/usr/bin/env python3
"""
trackpy_startup.py
Python startup script for project-local package tracking
Similar to .Rprofile for R

This file is loaded via PYTHONSTARTUP environment variable
"""

import os
import sys

# Detect environment
in_container = os.path.exists("/singularity") or os.getenv("SINGULARITY_CONTAINER")

# Set paths based on environment
if in_container:
    project_dir = "/project"
else:
    # Native Python - use current directory
    project_dir = os.getcwd()

# Ensure python_libs exists
python_libs = os.path.join(project_dir, "python_libs")
if not os.path.exists(python_libs):
    os.makedirs(python_libs, exist_ok=True)

# Source the tracking module if available
tracker_file = os.path.join(project_dir, "py_tools", "track.py")
tracker_loaded = False

if os.path.exists(tracker_file):
    try:
        with open(tracker_file, 'r') as f:
            exec(f.read(), globals())
        tracker_loaded = True
    except Exception as e:
        # Silent failure - will be reported in summary
        pass

# Display minimal environment info (only in interactive sessions)
if hasattr(sys, 'ps1') or 'IPython' in sys.modules:
    import platform
    py_version = platform.python_version()
    env_type = "container" if in_container else "native"
    tracker_status = "loaded" if tracker_loaded else "not loaded"
    pythonuserbase = os.getenv("PYTHONUSERBASE", "default")
    
    print(f"trackpy: {tracker_status} | Library: {pythonuserbase} | Python {py_version} ({env_type})")
EOF
else
    echo -e "${YELLOW}!${NC} py_tools/trackpy_startup.py already exists"
fi

# Create run_ipython.sh
if [ ! -f "run_ipython.sh" ]; then
    echo -e "${GREEN}✓${NC} Creating run_ipython.sh"
    cat > run_ipython.sh << 'EOF'
#!/bin/bash
PROJECT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"

# Create python_libs directory if it doesn't exist
mkdir -p "${PROJECT_DIR}/python_libs"

# Set environment variables
export PYTHONUSERBASE="${PROJECT_DIR}/python_libs"
export PIP_USER=1
export PATH="${PROJECT_DIR}/python_libs/bin:$PATH"
export PYTHONSTARTUP="${PROJECT_DIR}/py_tools/trackpy_startup.py"

# Check for --use-native flag
USE_NATIVE=false
IPYTHON_ARGS=()

for arg in "$@"; do
    if [ "$arg" = "--use-native" ]; then
        USE_NATIVE=true
    else
        IPYTHON_ARGS+=("$arg")
    fi
done

# Check if Singularity container exists
CONTAINER="${PROJECT_DIR}/scanpy.sif"

if [ "$USE_NATIVE" = true ]; then
    # Force native Python
    echo "Launching IPython (native - forced)..."
    
    if ! command -v ipython &> /dev/null; then
        echo "Error: IPython not found. Please install it:"
        echo "  pip install ipython"
        exit 1
    fi
    
    ipython "${IPYTHON_ARGS[@]}"
    
elif [ -f "$CONTAINER" ]; then
    # Container exists - use it (default)
    echo "Launching IPython in Singularity container..."
    singularity exec \
        --bind "${PROJECT_DIR}:/project" \
        --bind "${PROJECT_DIR}/python_libs:/project/python_libs" \
        "$CONTAINER" \
        ipython "${IPYTHON_ARGS[@]}"
else
    # No container - fall back to native
    echo "No container found. Launching IPython (native)..."
    
    if ! command -v ipython &> /dev/null; then
        echo "Error: IPython not found. Please install it:"
        echo "  pip install ipython"
        exit 1
    fi
    
    ipython "${IPYTHON_ARGS[@]}"
fi
EOF
    chmod +x run_ipython.sh
    echo -e "${GREEN}✓${NC} Made run_ipython.sh executable"
else
    echo -e "${YELLOW}!${NC} run_ipython.sh already exists"
fi

# Update .gitignore or create if needed
if [ ! -f ".gitignore" ]; then
    echo -e "${GREEN}✓${NC} Creating .gitignore"
    cat > .gitignore << 'EOF'
# Python package tracking
python_libs/
.python_install_history.json
.python_install_history.txt

# Python
__pycache__/
*.py[cod]
*$py.class
*.so
.Python

# Jupyter
.ipynb_checkpoints/
*.ipynb

# Singularity
*.sif

# Generated files
python_reproducibility_report_*.json
requirements.txt
install_packages.py
python_packages.tsv
python_install_history.tsv
EOF
else
    # Check if trackpy entries exist
    if ! grep -q "python_libs/" .gitignore 2>/dev/null; then
        echo -e "${YELLOW}!${NC} Appending trackpy entries to existing .gitignore"
        cat >> .gitignore << 'EOF'

# Python package tracking (added by trackpy setup)
python_libs/
.python_install_history.json
.python_install_history.txt
python_reproducibility_report_*.json
python_packages.tsv
python_install_history.tsv
EOF
    else
        echo -e "${YELLOW}!${NC} .gitignore already contains trackpy entries"
    fi
fi

# Summary
echo ""
echo -e "${BLUE}=====================================${NC}"
echo -e "${GREEN}✓ Setup complete!${NC}"
echo -e "${BLUE}=====================================${NC}"
echo ""
echo "trackpy structure created:"
echo "  py_tools/track.py       ✓"
echo "  py_tools/trackpy_startup.py"
echo "  python_libs/            - Project-local packages"
echo "  run_ipython.sh          - IPython launcher"
echo "  .gitignore              - Updated"
echo ""
echo "Next steps:"
echo "  1. Run: ./run_ipython.sh"
echo "  2. Install packages: trackpy.install_pip('package')"
echo "  3. Get help: trackpy.help()"
echo ""
