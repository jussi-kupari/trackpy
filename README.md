# trackpy - Python Package Tracking Module

A project-local package tracking system for Python, designed to work with both native Python and Singularity containers. Inspired by and compatible with the R trackR module.

## Overview

trackpy tracks Python package installations in project-specific directories, separating explicitly installed packages from automatically installed dependencies. This enables reproducible environments and seamless integration between development workflows and containerized execution.

## Features

- **Project-local package installation** - Packages install to `python_libs/` within your project
- **Installation tracking** - Records what you install, when, and how
- **Dependency separation** - Distinguishes manual installs from auto-installed dependencies  
- **Container integration** - Works with Singularity containers or native Python
- **Reproducibility tools** - Generates requirements.txt, install scripts, and reports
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
├── scanpy.sif                # Singularity container (optional)
└── README.md
```

## How It Works

### Environment Detection

trackpy automatically detects whether it's running in:
- **Singularity container** - Uses `/project` paths
- **Native Python** - Uses current directory paths

### Package Installation

When you install with `trackpy.install_pip()`:
1. Captures list of packages before installation
2. Runs `pip install` to `python_libs/`
3. Captures list of packages after installation
4. Records what was explicitly requested vs dependencies
5. Logs to `.python_install_history.json` and `.txt`

### Reproducibility

trackpy generates multiple reproducibility artifacts:
- **requirements.txt** - Standard pip requirements format
- **install_packages.py** - Executable Python script
- **Container scripts** - For Singularity definition files
- **JSON reports** - Complete package metadata

## Usage with Singularity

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

1. Develop interactively in container via `run_ipython.sh`
2. Install and track packages with trackpy
3. Generate requirements with `trackpy.generate_requirements()`
4. Rebuild container with tracked packages in `%post` section
5. Packages persist in `python_libs/` on host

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
- `python_reproducibility_report_*.json` - Complete report
- `python_packages.tsv` - Package list (if exported)
- `python_install_history.tsv` - History (if exported)

## Comparison with R trackR

trackpy mirrors the design of trackR for R:

| Feature | R (trackR) | Python (trackpy) |
|---------|-----------|------------------|
| Module directory | `r_tools/` | `py_tools/` |
| Package directory | `R_libs/` | `python_libs/` |
| Startup file | `.Rprofile` | `trackpy_startup.py` |
| Main module | `track.R` | `track.py` |
| Launcher | `run_r.sh` | `run_ipython.sh` |
| Install tracking | JSON + text logs | JSON + text logs |
| Reproducibility | Install scripts | Requirements + scripts |

Both systems work seamlessly with Singularity containers and provide project-local package management.

## Troubleshooting

### trackpy not loading

Check that:
1. `py_tools/track.py` exists
2. `py_tools/trackpy_startup.py` exists
3. Using `./run_ipython.sh` (sets PYTHONSTARTUP)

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

## Requirements

- Python 3.6+
- IPython
- Singularity (optional, for container support)

## License

[Your License Here]

## Credits

Inspired by trackR for R package tracking.
