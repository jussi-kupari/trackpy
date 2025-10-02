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
