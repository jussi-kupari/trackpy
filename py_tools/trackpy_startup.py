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
