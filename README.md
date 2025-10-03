# trackpy - Python Package Tracking Module

A project-local package tracking system for Python, designed to work with both native Python and Singularity containers. Inspired by and compatible with the R trackR module.

## Overview

trackpy tracks Python package installations in project-specific directories, separating explicitly installed packages from automatically installed dependencies. This enables reproducible environments and seamless integration between development workflows and containerized execution.

## Features

- **Project-local package installation** - Packages install to python_libs/ within your project
- **Installation tracking** - Records what you install, when, and how
- **Dependency separation** - Distinguishes manual installs from auto-installed dependencies
- **Container integration** - Works with Singularity containers or native Python
- **Reproducibility tools** - Generates requirements.txt, install scripts, and reports
- **Singularity support** - Generate and build container definitions
- **Environment parsing** - Import from requirements.txt and conda environment.yml
- **Multiple output formats** - Text, table, TSV, and JSON outputs

## Quick Start

### 1. Initial Setup

```bash
# Create a new project with trackpy
./setup_new_project.sh my_project

# Copy the tracking module
cp track.py my_project/py_tools/

# Enter project directory
cd my_project
```

### 2. Start IPython with Tracking

```bash
# Uses Singularity container if available, otherwise native Python
./run_ipython.sh

# Force native Python (skip container)
./run_ipython.sh --use-native
```

### 3. Install Packages with Tracking

```python
# Install from PyPI
trackpy.install_pip("numpy")
trackpy.install_pip(["pandas", "matplotlib", "seaborn"])

# Install from git repository
trackpy.install_git("git+https://github.com/user/repo.git")
```

### 4. View Installation History

```python
# Text format
trackpy.show_install_history()

# Table format (easier to scan)
trackpy.show_install_history(format_type="table")

# Export to TSV
trackpy.show_install_history(format_type="tsv", output_file="history.tsv")

# Filter by method or recent entries
trackpy.show_install_history(method="pip", recent=10)
```

### 5. Analyze Installed Packages

```python
# Summary view
trackpy.print_package_summary()

# Table format
trackpy.print_package_summary(format_type="table")

# Get detailed analysis
analysis = trackpy.analyze_packages()
analysis['manually_installed']  # Packages you installed
analysis['dependencies']         # Auto-installed dependencies
```

### 6. Generate Reproducibility Files

```python
# Generate requirements.txt
trackpy.generate_requirements()
trackpy.generate_requirements(include_dependencies=True)

# Generate Python install script
trackpy.generate_install_script()

# Generate container-ready script
trackpy.generate_container_install_script()
trackpy.generate_container_install_script(format_type="singularity_post")

# Generate JSON report
trackpy.generate_reproducibility_report()

# Generate everything at once
trackpy.generate_full_reproducibility()
```

## Project Structure

After setup, your project will have:

```
my_project/
├── py_tools/
│   ├── track.py              # Main tracking module
│   └── trackpy_startup.py    # Auto-loaded at IPython start
├── python_libs/              # Project-local packages
├── .python_install_history.json  # Installation log (JSON)
├── .python_install_history.txt   # Installation log (text)
├── run_ipython.sh            # IPython launcher
├── Singularity.def           # Container definition (generated)
├── scanpy.sif                # Singularity container (optional)
└── README.md
```

## How It Works

### Environment Detection

trackpy automatically detects whether it's running in:

- **Singularity container** - Uses /project paths
- **Native Python** - Uses current directory paths

### Package Installation

When you install with `trackpy.install_pip()`:

1. Captures list of packages before installation
2. Runs pip install to python_libs/
3. Captures list of packages after installation
4. Records what was explicitly requested vs dependencies
5. Logs to .python_install_history.json and .txt

### Reproducibility

trackpy generates multiple reproducibility artifacts:

- **requirements.txt** - Standard pip requirements format
- **install_packages.py** - Executable Python script
- **Container scripts** - For Singularity definition files
- **JSON reports** - Complete package metadata

## Singularity Container Support

### Generate Container Definition

```python
# Generate Singularity.def from tracked packages
trackpy.generate_singularity_def()

# With custom base image
trackpy.generate_singularity_def(
    base_image="docker://python:3.11-slim",
    include_dependencies=True
)

# Generate and build immediately
trackpy.generate_singularity_def(build_container=True)
```

### Build Container

```python
# Build from definition file
trackpy.build_singularity_container()

# Custom output name
trackpy.build_singularity_container("Singularity.def", "my_project.sif")
```

### Iterative Container Development

```python
# 1. Install packages during development
trackpy.install_pip("numpy")
trackpy.install_pip("pandas")

# 2. Check what's new since last container build
trackpy.compare_with_singularity()

# 3. Regenerate definition with all packages
trackpy.generate_singularity_def()

# 4. Build updated container
trackpy.build_singularity_container()
```

### Container Setup

Your Singularity definition should include:

```singularity
%environment
    export PYTHONUSERBASE="/project/python_libs"
    export PIP_USER=1
    export PATH="/project/python_libs/bin:$PATH"
```

### Running with Container

```bash
# Automatically uses container if scanpy.sif exists
./run_ipython.sh

# The container mounts:
# - Project directory → /project
# - python_libs/ → /project/python_libs
```

### Container + Native Workflow

1. Develop interactively in container via run_ipython.sh
2. Install and track packages with trackpy
3. Generate container definition with `trackpy.generate_singularity_def()`
4. Build container with updated packages
5. Packages persist in python_libs/ on host

## Parsing Existing Environments

### From requirements.txt

```python
# Generate install script from requirements.txt
trackpy.generate_script_from_requirements()

# Use exact versions from file
trackpy.generate_script_from_requirements(
    "requirements.txt", 
    pin_versions=True
)

# Install latest versions (ignore pins)
trackpy.generate_script_from_requirements(
    "requirements.txt", 
    pin_versions=False
)
```

### From conda environment.yml

```python
# Parse conda environment (pip packages only)
trackpy.generate_script_from_conda_env()

# Include both conda and pip packages
trackpy.generate_script_from_conda_env(
    "environment.yml", 
    pip_only=False
)

# Use exact versions
trackpy.generate_script_from_conda_env(
    "environment.yml", 
    pin_versions=True
)
```

**Note**: Parsing conda environment.yml requires PyYAML:
```bash
pip install pyyaml
```

## Usage with Native Python

Works identically without a container:

```bash
# No container needed
./run_ipython.sh

# Packages install to ./python_libs/
# Everything else works the same
```

## Advanced Usage

### Get Help

```python
# Paged help documentation
trackpy.help()

# Print all at once
trackpy.help(use_pager=False)
```

### Disable Paging

```python
# For long outputs, paging is default
trackpy.show_install_history(use_pager=False)
trackpy.print_package_summary(use_pager=False)
```

### Export Data

```python
# Export to TSV for analysis in R, Excel, etc.
trackpy.show_install_history(format_type="tsv", output_file="install_history.tsv")
trackpy.print_package_summary(format_type="tsv", output_file="packages.tsv")
```

### Programmatic Access

```python
# Get raw data structures
analysis = trackpy.analyze_packages()

# Access specific package info
for pkg_name, pkg_info in analysis['manually_installed'].items():
    print(f"{pkg_name}: {pkg_info['version']}")
```

## Files Generated

### Tracking Files

- `.python_install_history.json` - Structured install log
- `.python_install_history.txt` - Human-readable install log

### Reproducibility Files

- `requirements.txt` - Package requirements
- `install_packages.py` - Installation script
- `install_from_requirements.py` - Script from parsed requirements.txt
- `install_from_conda.py` - Script from parsed environment.yml
- `python_reproducibility_report_*.json` - Complete report
- `python_packages.tsv` - Package list (if exported)
- `python_install_history.tsv` - History (if exported)

### Container Files

- `Singularity.def` - Container definition
- `*.sif` - Built container image

## Complete Workflow Examples

### 1. Track New Project

```python
# Install packages as you develop
trackpy.install_pip("numpy")
trackpy.install_pip(["pandas", "matplotlib"])

# View what you've installed
trackpy.show_install_history(format_type="table")

# Generate reproducibility files
trackpy.generate_full_reproducibility()
```

### 2. Reproduce Existing Environment

```python
# From requirements.txt
trackpy.generate_script_from_requirements("requirements.txt")
# Then run: python install_from_requirements.py

# From conda environment.yml
trackpy.generate_script_from_conda_env("environment.yml")
# Then run: python install_from_conda.py
```

### 3. Build Production Container

```python
# After development, create container
trackpy.generate_singularity_def(
    include_dependencies=True,
    system_deps=["libhdf5-dev", "libnetcdf-dev"]
)

# Build container
trackpy.build_singularity_container()

# Container now has all tracked packages built-in
```

### 4. Update Existing Container

```python
# Install new packages during development
trackpy.install_pip("scikit-learn")

# Check what's changed
trackpy.compare_with_singularity()

# Regenerate and rebuild
trackpy.generate_singularity_def()
trackpy.build_singularity_container()
```

## Comparison with R trackR

trackpy mirrors the design of trackR for R:

| Feature | R (trackR) | Python (trackpy) |
|---------|------------|------------------|
| Module directory | r_tools/ | py_tools/ |
| Package directory | R_libs/ | python_libs/ |
| Startup file | .Rprofile | trackpy_startup.py |
| Main module | track.R | track.py |
| Launcher | run_r.sh | run_ipython.sh |
| Install tracking | JSON + text logs | JSON + text logs |
| Reproducibility | Install scripts | Requirements + scripts |
| Container support | Singularity def generation | Singularity def generation |
| Environment parsing | renv.lock | requirements.txt, environment.yml |

Both systems work seamlessly with Singularity containers and provide project-local package management.

## Troubleshooting

### trackpy not loading

Check that:
- `py_tools/track.py` exists
- `py_tools/trackpy_startup.py` exists
- Using `./run_ipython.sh` (sets PYTHONSTARTUP)

### Packages installing to wrong location

Verify environment variables:
```bash
echo $PYTHONUSERBASE  # Should be /path/to/project/python_libs
echo $PIP_USER        # Should be 1
```

### Container not found

```bash
# Container expected at: ./scanpy.sif
# Use --use-native to skip container check
./run_ipython.sh --use-native
```

### Singularity build fails

Ensure:
- Singularity is installed and in PATH
- You have permissions (or use `--fakeroot`)
- Definition file syntax is valid

### PyYAML not found (for conda parsing)

```bash
pip install pyyaml
```

## Requirements

- Python 3.6+
- IPython
- pip
- Singularity (optional, for container support)
- PyYAML (optional, for conda environment.yml parsing)

## License

[Your License Here]

## Credits

Inspired by trackR for R package tracking.
