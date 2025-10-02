#!/usr/bin/env python3
"""
trackpy - Python Package Tracking Module
Version 1.0

Tracks project-specific Python package installations and integrates with
Python/IPython running in Singularity containers or native environments.

Similar to trackR for R packages.
"""

import os
import sys
import json
import subprocess
import platform
from datetime import datetime
from pathlib import Path
import importlib.metadata
import importlib.util

# Create namespace-like object to avoid cluttering global environment
class TrackPy:
    """Package tracking namespace"""
    
    def __init__(self):
        self.project_dir = self._get_project_dir()
        self.lib_path = os.path.join(self.project_dir, "python_libs")
        self.log_file_json = os.path.join(self.project_dir, ".python_install_history.json")
        self.log_file_txt = os.path.join(self.project_dir, ".python_install_history.txt")
    
    def _get_project_dir(self):
        """Get project directory based on environment"""
        in_container = os.path.exists("/singularity") or os.getenv("SINGULARITY_CONTAINER")
        if in_container:
            return "/project"
        else:
            return os.getcwd()
    
    def _get_installed_packages(self):
        """Get list of currently installed packages in project library"""
        packages = set()
        site_packages = Path(self.lib_path)
        
        # Find site-packages directory
        for py_dir in site_packages.glob("lib/python*/site-packages"):
            if py_dir.exists():
                # Get package names from dist-info directories
                for dist_info in py_dir.glob("*.dist-info"):
                    pkg_name = dist_info.name.rsplit('-', 1)[0]
                    packages.add(pkg_name)
        
        return packages
    
    def _extract_package_name(self, pkg_string):
        """Extract package name from various reference formats"""
        if not pkg_string:
            return ""
        
        # Handle git URLs: git+https://github.com/user/repo.git
        if pkg_string.startswith("git+"):
            pkg_string = pkg_string.split("/")[-1].replace(".git", "")
        
        # Handle GitHub shortcuts: git+https://... or user/repo
        if "/" in pkg_string and not pkg_string.startswith("git+"):
            pkg_string = pkg_string.split("/")[-1]
        
        # Remove version specifiers: package>=1.0.0
        for sep in [">=", "<=", "==", "!=", ">", "<", "~="]:
            if sep in pkg_string:
                pkg_string = pkg_string.split(sep)[0]
        
        # Remove extras: package[extra]
        if "[" in pkg_string:
            pkg_string = pkg_string.split("[")[0]
        
        return pkg_string.strip()
    
    def _generate_pip_command(self, packages, method="pip", options=None):
        """Generate actual pip command (not tracking wrapper)"""
        if not packages:
            return "# No packages specified"
        
        if isinstance(packages, str):
            packages = [packages]
        
        cmd_parts = ["pip", "install"]
        
        if options:
            cmd_parts.extend(options)
        
        if method == "git":
            # Git URLs are already in the right format
            cmd_parts.extend(packages)
        else:
            # Regular packages
            cmd_parts.extend(packages)
        
        return " ".join(cmd_parts)
    
    def install_tracked(self, packages, method="pip", options=None):
        """
        Install and track Python packages
        
        Args:
            packages: Package name(s) - string or list
            method: Installation method ("pip", "git", "conda")
            options: Additional pip options (list)
        """
        if not packages:
            raise ValueError("No packages specified")
        
        if isinstance(packages, str):
            packages = [packages]
        
        if method not in ["pip", "git", "conda"]:
            raise ValueError("Invalid method. Use 'pip', 'git', or 'conda'")
        
        # Capture pre-install state
        packages_before = self._get_installed_packages()
        
        # Extract clean package names for tracking
        package_names = [self._extract_package_name(pkg) for pkg in packages]
        
        # Generate the actual command
        actual_command = self._generate_pip_command(packages, method, options)
        
        # Record installation attempt
        install_log = {
            "timestamp": datetime.now().isoformat(),
            "packages": packages,
            "package_names": package_names,
            "method": method,
            "python_version": platform.python_version(),
            "platform": platform.platform(),
            "command": f"trackpy.install_tracked({packages}, method='{method}')",
            "actual_command": actual_command,
            "success": False,
            "output": None
        }
        
        # Perform installation
        try:
            cmd = ["pip", "install"]
            if options:
                cmd.extend(options)
            cmd.extend(packages)
            
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                check=True
            )
            
            install_log["success"] = True
            install_log["output"] = "Installation completed successfully"
            
            # Capture post-install state
            packages_after = self._get_installed_packages()
            newly_installed = packages_after - packages_before
            
            install_log["all_installed"] = list(newly_installed)
            install_log["dependencies_installed"] = list(newly_installed - set(package_names))
            
            print(f"✓ Installation successful: {', '.join(packages)}")
            if install_log["dependencies_installed"]:
                deps = install_log["dependencies_installed"][:10]
                deps_str = ", ".join(deps)
                if len(install_log["dependencies_installed"]) > 10:
                    deps_str += "..."
                print(f"  Dependencies also installed: {deps_str}")
        
        except subprocess.CalledProcessError as e:
            install_log["success"] = False
            install_log["output"] = e.stderr if e.stderr else str(e)
            print(f"✗ Installation failed: {e.stderr if e.stderr else str(e)}")
        
        # Save to log
        self._save_install_log(install_log)
        
        return install_log
    
    def _save_install_log(self, log_entry):
        """Save installation log to JSON and text files"""
        # Load existing logs
        if os.path.exists(self.log_file_json):
            try:
                with open(self.log_file_json, 'r') as f:
                    existing_logs = json.load(f)
            except json.JSONDecodeError:
                existing_logs = []
        else:
            existing_logs = []
        
        # Append new log
        existing_logs.append(log_entry)
        
        # Save JSON
        try:
            with open(self.log_file_json, 'w') as f:
                json.dump(existing_logs, f, indent=2)
        except Exception as e:
            print(f"Warning: Failed to save JSON log: {e}")
        
        # Save text version
        status = "+" if log_entry["success"] else "x"
        packages_str = ", ".join(log_entry["packages"]) if log_entry["packages"] else "none"
        
        txt_entry = f"""[{log_entry['timestamp']}] {status} {log_entry['method']}
  Packages: {packages_str}
  Method: {log_entry['method']}
  Command: {log_entry['actual_command']}
"""
        
        if log_entry.get("dependencies_installed"):
            deps = log_entry["dependencies_installed"][:10]
            deps_str = ", ".join(deps)
            if len(log_entry["dependencies_installed"]) > 10:
                deps_str += "..."
            txt_entry += f"  Dependencies: {deps_str}\n"
        
        txt_entry += "\n"
        
        try:
            with open(self.log_file_txt, 'a') as f:
                f.write(txt_entry)
        except Exception as e:
            print(f"Warning: Failed to save text log: {e}")
        
        print("✓ Installation logged")
    
    def show_install_history(self, recent=None, method=None, format_type="text", output_file=None, use_pager=True):
        """
        Show installation history
        
        Args:
            recent: Number of recent installations to show (None for all)
            method: Filter by installation method
            format_type: Output format ("text", "table", "tsv")
            output_file: Save to file (for tsv format)
            use_pager: Use pager for long output (default: True)
        """
        if not os.path.exists(self.log_file_json):
            print("No installation history found")
            return None
        
        try:
            with open(self.log_file_json, 'r') as f:
                history = json.load(f)
        except Exception as e:
            print(f"Failed to read installation history: {e}")
            return None
        
        if not history:
            print("No installation history found")
            return None
        
        # Filter by method if specified
        if method:
            history = [h for h in history if h.get("method") == method]
        
        # Limit to recent if specified
        if recent and isinstance(recent, int) and recent > 0:
            history = history[-recent:]
        
        if format_type == "table":
            output = self._format_history_table(history)
            self._display_output(output, use_pager)
            return None  # Don't return data to avoid printing
        elif format_type == "tsv":
            self._export_history_tsv(history, output_file)
            return None  # Don't return data to avoid printing
        else:  # text format (original)
            output_lines = []
            output_lines.append("\n" + "=" * 50)
            output_lines.append(" Python Package Installation History")
            output_lines.append("=" * 50 + "\n")
            
            for entry in history:
                status = "+" if entry.get("success") else "x"
                timestamp = entry.get("timestamp", "unknown")
                method = entry.get("method", "unknown")
                packages = ", ".join(entry.get("packages", []))
                command = entry.get("actual_command", "unknown")
                
                output_lines.append(f"{status} {timestamp}")
                output_lines.append(f"   Method: {method}")
                output_lines.append(f"   Packages: {packages}")
                output_lines.append(f"   Command: {command}")
                
                if entry.get("dependencies_installed"):
                    deps = entry["dependencies_installed"][:5]
                    deps_str = ", ".join(deps)
                    if len(entry["dependencies_installed"]) > 5:
                        deps_str += "..."
                    output_lines.append(f"   Dependencies: {deps_str}")
                
                if not entry.get("success") and entry.get("output"):
                    output = entry["output"][:100]
                    output_lines.append(f"   Error: {output}")
                
                output_lines.append("")
            
            self._display_output("\n".join(output_lines), use_pager)
            return None  # Don't return data to avoid printing
        
        return None  # Don't return history data to avoid JSON output
    
    def _format_history_table(self, history):
        """Format installation history as a table (returns string)"""
        if not history:
            return "No installation history"
        
        lines = []
        
        # Column widths
        col_widths = {
            "status": 3,
            "timestamp": 19,
            "method": 8,
            "packages": 40,
            "deps": 15
        }
        
        # Header
        lines.append("\n" + "=" * 90)
        lines.append(" Python Package Installation History")
        lines.append("=" * 90)
        
        header = (
            f"{'St':<{col_widths['status']}} "
            f"{'Timestamp':<{col_widths['timestamp']}} "
            f"{'Method':<{col_widths['method']}} "
            f"{'Packages':<{col_widths['packages']}} "
            f"{'Deps':<{col_widths['deps']}}"
        )
        lines.append(header)
        lines.append("-" * 90)
        
        # Rows
        for entry in history:
            status = "+" if entry.get("success") else "x"
            timestamp = entry.get("timestamp", "unknown")[:19]
            method = entry.get("method", "unknown")
            packages = ", ".join(entry.get("packages", []))
            if len(packages) > col_widths["packages"]:
                packages = packages[:col_widths["packages"]-3] + "..."
            
            dep_count = len(entry.get("dependencies_installed", []))
            deps = f"+{dep_count}" if dep_count > 0 else "-"
            
            row = (
                f"{status:<{col_widths['status']}} "
                f"{timestamp:<{col_widths['timestamp']}} "
                f"{method:<{col_widths['method']}} "
                f"{packages:<{col_widths['packages']}} "
                f"{deps:<{col_widths['deps']}}"
            )
            lines.append(row)
        
        lines.append("=" * 90 + "\n")
        return "\n".join(lines)
    
    def _print_history_table(self, history):
        """Print installation history as a formatted table"""
        print(self._format_history_table(history))
    
    def _export_history_tsv(self, history, output_file=None):
        """Export installation history to TSV format"""
        if output_file is None:
            output_file = "python_install_history.tsv"
        
        try:
            lines = [
                "\t".join([
                    "Status",
                    "Timestamp",
                    "Method",
                    "Packages",
                    "Command",
                    "Dependencies",
                    "Python_Version",
                    "Success"
                ])
            ]
            
            for entry in history:
                status = "success" if entry.get("success") else "failed"
                timestamp = entry.get("timestamp", "")
                method = entry.get("method", "")
                packages = ";".join(entry.get("packages", []))
                command = entry.get("actual_command", "")
                deps = ";".join(entry.get("dependencies_installed", []))
                py_version = entry.get("python_version", "")
                success = "TRUE" if entry.get("success") else "FALSE"
                
                lines.append("\t".join([
                    status,
                    timestamp,
                    method,
                    packages,
                    command,
                    deps,
                    py_version,
                    success
                ]))
            
            with open(output_file, 'w') as f:
                f.write("\n".join(lines))
            
            print(f"✓ Installation history exported to: {output_file}")
            print(f"  Total entries: {len(history)}")
        
        except Exception as e:
            print(f"Failed to export TSV: {e}")
    
    def analyze_packages(self, lib_path=None):
        """
        Analyze installed Python packages
        
        Args:
            lib_path: Path to Python library directory (default: python_libs)
        
        Returns:
            Dictionary with manually_installed, dependencies, and summary
        """
        if lib_path is None:
            lib_path = self.lib_path
        
        if not os.path.exists(lib_path):
            print(f"Python library directory not found: {lib_path}")
            return {
                "manually_installed": {},
                "dependencies": {},
                "summary": {
                    "total_packages": 0,
                    "manually_installed_count": 0,
                    "dependencies_count": 0
                }
            }
        
        # Read install history log
        install_log = []
        if os.path.exists(self.log_file_json):
            try:
                with open(self.log_file_json, 'r') as f:
                    install_log = json.load(f)
            except Exception as e:
                print(f"Warning: Failed to read install log: {e}")
        
        # Get all installed packages using importlib.metadata
        manually_installed = {}
        dependencies = {}
        
        try:
            # Get packages in our local library
            site_packages = Path(lib_path)
            for py_dir in site_packages.glob("lib/python*/site-packages"):
                if not py_dir.exists():
                    continue
                
                # Add to sys.path temporarily to read metadata
                sys.path.insert(0, str(py_dir))
                
                try:
                    for dist in importlib.metadata.distributions():
                        pkg_name = dist.name
                        
                        # Get metadata
                        metadata = {
                            "name": pkg_name,
                            "version": dist.version,
                            "summary": dist.metadata.get("Summary", ""),
                            "home_page": dist.metadata.get("Home-page", ""),
                            "author": dist.metadata.get("Author", ""),
                            "requires": dist.metadata.get_all("Requires-Dist", [])
                        }
                        
                        # Check if manually installed
                        is_manual = False
                        install_info = None
                        
                        for entry in install_log:
                            if pkg_name in entry.get("package_names", []) or \
                               pkg_name in entry.get("packages", []):
                                is_manual = True
                                install_info = entry
                                break
                        
                        if is_manual and install_info:
                            metadata["install_timestamp"] = install_info.get("timestamp")
                            metadata["install_method"] = install_info.get("method")
                            metadata["install_command"] = install_info.get("actual_command")
                            manually_installed[pkg_name] = metadata
                        else:
                            dependencies[pkg_name] = metadata
                
                except Exception as e:
                    print(f"Warning: Error reading package metadata: {e}")
                finally:
                    # Remove from sys.path
                    sys.path.pop(0)
        
        except Exception as e:
            print(f"Error analyzing packages: {e}")
        
        summary = {
            "total_packages": len(manually_installed) + len(dependencies),
            "manually_installed_count": len(manually_installed),
            "dependencies_count": len(dependencies),
            "python_version": platform.python_version(),
            "lib_path": lib_path
        }
        
        return {
            "manually_installed": manually_installed,
            "dependencies": dependencies,
            "summary": summary
        }
    
    def print_package_summary(self, analysis=None, format_type="text", output_file=None, use_pager=True):
        """
        Print package analysis summary
        
        Args:
            analysis: Analysis result (if None, will run analyze_packages())
            format_type: Output format ("text", "table", "tsv")
            output_file: Save to file (for tsv format)
            use_pager: Use pager for long output (default: True)
        """
        if analysis is None:
            analysis = self.analyze_packages()
        
        if format_type == "table":
            output = self._format_packages_table(analysis)
            self._display_output(output, use_pager)
            return None  # Don't return data to avoid printing
        elif format_type == "tsv":
            self._export_packages_tsv(analysis, output_file)
            return None  # Don't return data to avoid printing
        else:  # text format (original)
            output_lines = []
            summary = analysis["summary"]
            
            output_lines.append("\n" + "=" * 50)
            output_lines.append(" Python Package Analysis Summary")
            output_lines.append("=" * 50)
            output_lines.append(f"Python version: {summary['python_version']}")
            output_lines.append(f"Library path: {summary['lib_path']}")
            output_lines.append(f"Total packages: {summary['total_packages']}")
            output_lines.append(f"Manually installed: {summary['manually_installed_count']}")
            output_lines.append(f"Dependencies: {summary['dependencies_count']}")
            
            if analysis["manually_installed"]:
                output_lines.append("\nManually installed packages:")
                for pkg_name, pkg_info in analysis["manually_installed"].items():
                    version = pkg_info.get("version", "unknown")
                    method = pkg_info.get("install_method", "unknown")
                    output_lines.append(f"  - {pkg_name} ({version}) [{method}]")
            
            if analysis["dependencies"]:
                output_lines.append("\nAuto-installed dependencies (no install history):")
                dep_names = list(analysis["dependencies"].keys())
                if len(dep_names) > 20:
                    output_lines.append(f"  {', '.join(dep_names[:20])}")
                    output_lines.append(f"  ... and {len(dep_names) - 20} more")
                else:
                    output_lines.append(f"  {', '.join(dep_names)}")
            
            self._display_output("\n".join(output_lines), use_pager)
        
        return None  # Don't return data for text format either
    
    def _format_packages_table(self, analysis):
        """Format package analysis as a table (returns string)"""
        lines = []
        
        lines.append("\n" + "=" * 100)
        lines.append(" Python Package Analysis Summary")
        lines.append("=" * 100)
        
        summary = analysis["summary"]
        lines.append(f"Python: {summary['python_version']} | ")
        lines.append(f"Total: {summary['total_packages']} | ")
        lines.append(f"Manual: {summary['manually_installed_count']} | ")
        lines.append(f"Dependencies: {summary['dependencies_count']}")
        lines.append("-" * 100)
        
        if analysis["manually_installed"]:
            lines.append("\n MANUALLY INSTALLED PACKAGES")
            lines.append("-" * 100)
            
            col_widths = {
                "name": 30,
                "version": 15,
                "method": 10,
                "installed": 20
            }
            
            header = (
                f"{'Package':<{col_widths['name']}} "
                f"{'Version':<{col_widths['version']}} "
                f"{'Method':<{col_widths['method']}} "
                f"{'Installed':<{col_widths['installed']}}"
            )
            lines.append(header)
            lines.append("-" * 100)
            
            for pkg_name, pkg_info in sorted(analysis["manually_installed"].items()):
                name = pkg_name
                if len(name) > col_widths["name"]:
                    name = name[:col_widths["name"]-3] + "..."
                
                version = pkg_info.get("version", "unknown")
                if len(version) > col_widths["version"]:
                    version = version[:col_widths["version"]-3] + "..."
                
                method = pkg_info.get("install_method", "unknown")
                timestamp = pkg_info.get("install_timestamp", "")
                if timestamp:
                    timestamp = timestamp[:19]  # Trim to YYYY-MM-DD HH:MM:SS
                else:
                    timestamp = "unknown"
                
                row = (
                    f"{name:<{col_widths['name']}} "
                    f"{version:<{col_widths['version']}} "
                    f"{method:<{col_widths['method']}} "
                    f"{timestamp:<{col_widths['installed']}}"
                )
                lines.append(row)
        
        if analysis["dependencies"]:
            lines.append("\n AUTO-INSTALLED DEPENDENCIES")
            lines.append("-" * 100)
            
            col_widths = {
                "name": 30,
                "version": 15,
                "summary": 50
            }
            
            header = (
                f"{'Package':<{col_widths['name']}} "
                f"{'Version':<{col_widths['version']}} "
                f"{'Summary':<{col_widths['summary']}}"
            )
            lines.append(header)
            lines.append("-" * 100)
            
            # Show first 20 dependencies
            dep_items = sorted(analysis["dependencies"].items())[:20]
            for pkg_name, pkg_info in dep_items:
                name = pkg_name
                if len(name) > col_widths["name"]:
                    name = name[:col_widths["name"]-3] + "..."
                
                version = pkg_info.get("version", "unknown")
                if len(version) > col_widths["version"]:
                    version = version[:col_widths["version"]-3] + "..."
                
                summary = pkg_info.get("summary", "")
                if len(summary) > col_widths["summary"]:
                    summary = summary[:col_widths["summary"]-3] + "..."
                
                row = (
                    f"{name:<{col_widths['name']}} "
                    f"{version:<{col_widths['version']}} "
                    f"{summary:<{col_widths['summary']}}"
                )
                lines.append(row)
            
            remaining = len(analysis["dependencies"]) - 20
            if remaining > 0:
                lines.append(f"\n... and {remaining} more dependencies")
        
        lines.append("=" * 100 + "\n")
        return "\n".join(lines)
    
    def _print_packages_table(self, analysis):
        """Print package analysis as a formatted table"""
        print(self._format_packages_table(analysis))
    
    def _export_packages_tsv(self, analysis, output_file=None):
        """Export package analysis to TSV format"""
        if output_file is None:
            output_file = "python_packages.tsv"
        
        try:
            lines = [
                "\t".join([
                    "Package",
                    "Version",
                    "Type",
                    "Install_Method",
                    "Install_Timestamp",
                    "Summary",
                    "Home_Page"
                ])
            ]
            
            # Manually installed packages
            for pkg_name, pkg_info in sorted(analysis["manually_installed"].items()):
                lines.append("\t".join([
                    pkg_name,
                    pkg_info.get("version", ""),
                    "manual",
                    pkg_info.get("install_method", ""),
                    pkg_info.get("install_timestamp", ""),
                    pkg_info.get("summary", ""),
                    pkg_info.get("home_page", "")
                ]))
            
            # Dependencies
            for pkg_name, pkg_info in sorted(analysis["dependencies"].items()):
                lines.append("\t".join([
                    pkg_name,
                    pkg_info.get("version", ""),
                    "dependency",
                    "",
                    "",
                    pkg_info.get("summary", ""),
                    pkg_info.get("home_page", "")
                ]))
            
            with open(output_file, 'w') as f:
                f.write("\n".join(lines))
            
            print(f"✓ Package analysis exported to: {output_file}")
            print(f"  Total packages: {analysis['summary']['total_packages']}")
            print(f"  Manual: {analysis['summary']['manually_installed_count']}")
            print(f"  Dependencies: {analysis['summary']['dependencies_count']}")
        
        except Exception as e:
            print(f"Failed to export TSV: {e}")
    
    def generate_requirements(self, output_file="requirements.txt", include_dependencies=False):
        """
        Generate requirements.txt file
        
        Args:
            output_file: Output file path
            include_dependencies: Include auto-installed dependencies
        """
        analysis = self.analyze_packages()
        
        lines = [
            "# Python Package Requirements",
            f"# Generated: {datetime.now().isoformat()}",
            f"# Python version: {analysis['summary']['python_version']}",
            f"# Primary packages: {analysis['summary']['manually_installed_count']}",
            f"# Dependency packages: {'included' if include_dependencies else 'excluded'}",
            ""
        ]
        
        # Add manually installed packages
        if analysis["manually_installed"]:
            lines.append("# Primary packages (explicitly installed)")
            for pkg_name, pkg_info in analysis["manually_installed"].items():
                version = pkg_info.get("version", "")
                if version:
                    lines.append(f"{pkg_name}=={version}")
                else:
                    lines.append(pkg_name)
            lines.append("")
        
        # Add dependencies if requested
        if include_dependencies and analysis["dependencies"]:
            lines.append("# Dependency packages (auto-installed)")
            for pkg_name, pkg_info in analysis["dependencies"].items():
                version = pkg_info.get("version", "")
                if version:
                    lines.append(f"{pkg_name}=={version}")
                else:
                    lines.append(pkg_name)
        
        try:
            with open(output_file, 'w') as f:
                f.write("\n".join(lines))
            
            print(f"✓ Requirements file saved: {output_file}")
            print(f"  Primary packages: {analysis['summary']['manually_installed_count']}")
            print(f"  Dependency packages: {analysis['summary']['dependencies_count'] if include_dependencies else 'excluded'}")
        
        except Exception as e:
            print(f"Failed to write requirements file: {e}")
        
        return output_file
    
    def generate_install_script(self, output_file="install_packages.py", 
                               include_dependencies=False):
        """
        Generate Python installation script
        
        Args:
            output_file: Output file path
            include_dependencies: Include auto-installed dependencies
        """
        analysis = self.analyze_packages()
        
        lines = [
            "#!/usr/bin/env python3",
            '"""',
            "Python Package Installation Script",
            f"Generated: {datetime.now().isoformat()}",
            f"Python version: {analysis['summary']['python_version']}",
            f"Primary packages: {analysis['summary']['manually_installed_count']}",
            f"Dependency packages: {'included' if include_dependencies else 'excluded'}",
            '"""',
            "",
            "import subprocess",
            "import sys",
            "",
            "def install_package(package):",
            '    """Install a single package"""',
            '    print(f"Installing {package}...")',
            "    try:",
            '        subprocess.run([sys.executable, "-m", "pip", "install", package], check=True)',
            '        print(f"✓ {package} installed successfully")',
            "    except subprocess.CalledProcessError as e:",
            '        print(f"✗ Failed to install {package}: {e}")',
            "",
            "if __name__ == '__main__':",
            '    print("Installing packages...")',
            '    print()',
            ""
        ]
        
        # Add primary packages
        if analysis["manually_installed"]:
            lines.append("    # Primary packages (explicitly installed)")
            for pkg_name, pkg_info in analysis["manually_installed"].items():
                version = pkg_info.get("version", "")
                if version:
                    lines.append(f'    install_package("{pkg_name}=={version}")')
                else:
                    lines.append(f'    install_package("{pkg_name}")')
            lines.append("")
        
        # Add dependencies if requested
        if include_dependencies and analysis["dependencies"]:
            lines.append("    # Dependency packages (auto-installed)")
            for pkg_name, pkg_info in analysis["dependencies"].items():
                version = pkg_info.get("version", "")
                if version:
                    lines.append(f'    install_package("{pkg_name}=={version}")')
                else:
                    lines.append(f'    install_package("{pkg_name}")')
            lines.append("")
        
        lines.append('    print()')
        lines.append('    print("Installation complete!")')
        
        try:
            with open(output_file, 'w') as f:
                f.write("\n".join(lines))
            
            # Make executable
            os.chmod(output_file, 0o755)
            
            print(f"✓ Install script saved: {output_file}")
            print(f"  Primary packages: {analysis['summary']['manually_installed_count']}")
            print(f"  Dependency packages: {analysis['summary']['dependencies_count'] if include_dependencies else 'excluded'}")
        
        except Exception as e:
            print(f"Failed to write install script: {e}")
        
        return output_file
    
    def generate_container_install_script(self, output_file="install_for_container.py",
                                         include_dependencies=False,
                                         format_type="python_script"):
        """
        Generate container-ready installation script
        
        Args:
            output_file: Output file path
            include_dependencies: Include auto-installed dependencies
            format_type: "python_script" or "singularity_post"
        """
        analysis = self.analyze_packages()
        
        if format_type == "python_script":
            # Same as generate_install_script but with container note
            lines = [
                "#!/usr/bin/env python3",
                '"""',
                "Python Package Installation Script for Container",
                f"Generated: {datetime.now().isoformat()}",
                f"Python version: {analysis['summary']['python_version']}",
                f"Primary packages: {analysis['summary']['manually_installed_count']}",
                f"Dependency packages: {'included' if include_dependencies else 'excluded'}",
                "",
                "Note: This script uses standard pip commands",
                "Suitable for use in Singularity container %post section",
                '"""',
                "",
                "import subprocess",
                "import sys",
                "",
                "def install_package(package):",
                '    """Install a single package"""',
                '    print(f"Installing {package}...")',
                "    subprocess.run([sys.executable, '-m', 'pip', 'install', package], check=True)",
                "",
                "if __name__ == '__main__':",
                '    print("Installing packages...")',
                ""
            ]
            
            if analysis["manually_installed"]:
                lines.append("    # Primary packages")
                for pkg_name, pkg_info in analysis["manually_installed"].items():
                    version = pkg_info.get("version", "")
                    if version:
                        lines.append(f'    install_package("{pkg_name}=={version}")')
                    else:
                        lines.append(f'    install_package("{pkg_name}")')
                lines.append("")
            
            if include_dependencies and analysis["dependencies"]:
                lines.append("    # Dependencies")
                for pkg_name, pkg_info in analysis["dependencies"].items():
                    version = pkg_info.get("version", "")
                    if version:
                        lines.append(f'    install_package("{pkg_name}=={version}")')
                    else:
                        lines.append(f'    install_package("{pkg_name}")')
            
            lines.append('    print("Installation complete!")')
        
        else:  # singularity_post
            lines = [
                "# Add these lines to your Singularity definition %post section",
                f"# Generated: {datetime.now().isoformat()}",
                f"# Based on Python version: {analysis['summary']['python_version']}",
                f"# Primary packages: {analysis['summary']['manually_installed_count']}",
                f"# Dependency packages: {'included' if include_dependencies else 'excluded'}",
                ""
            ]
            
            if analysis["manually_installed"]:
                lines.append("# Primary packages (explicitly installed)")
                for pkg_name, pkg_info in analysis["manually_installed"].items():
                    version = pkg_info.get("version", "")
                    if version:
                        lines.append(f'    pip install {pkg_name}=={version}')
                    else:
                        lines.append(f'    pip install {pkg_name}')
                lines.append("")
            
            if include_dependencies and analysis["dependencies"]:
                lines.append("# Dependency packages (auto-installed)")
                for pkg_name, pkg_info in analysis["dependencies"].items():
                    version = pkg_info.get("version", "")
                    if version:
                        lines.append(f'    pip install {pkg_name}=={version}')
                    else:
                        lines.append(f'    pip install {pkg_name}')
        
        try:
            with open(output_file, 'w') as f:
                f.write("\n".join(lines))
            
            if format_type == "python_script":
                os.chmod(output_file, 0o755)
            
            print(f"✓ Container install script saved: {output_file}")
            print(f"  Format: {format_type}")
            print(f"  Primary packages: {analysis['summary']['manually_installed_count']}")
            print(f"  Dependency packages: {analysis['summary']['dependencies_count'] if include_dependencies else 'excluded'}")
        
        except Exception as e:
            print(f"Failed to write container script: {e}")
        
        return output_file
    
    def generate_reproducibility_report(self, output_file=None):
        """Generate detailed reproducibility report in JSON format"""
        analysis = self.analyze_packages()
        
        report = {
            "generated_at": datetime.now().isoformat(),
            "python_version": platform.python_version(),
            "platform": platform.platform(),
            "lib_path": analysis["summary"]["lib_path"],
            "total_packages": analysis["summary"]["total_packages"],
            "manually_installed": analysis["manually_installed"],
            "dependencies": analysis["dependencies"]
        }
        
        if output_file is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_file = f"python_reproducibility_report_{timestamp}.json"
        
        try:
            with open(output_file, 'w') as f:
                json.dump(report, f, indent=2)
            
            print(f"✓ Reproducibility report saved: {output_file}")
            print(f"  Total packages: {report['total_packages']}")
            print(f"  Manually installed: {len(analysis['manually_installed'])}")
            print(f"  Dependencies: {len(analysis['dependencies'])}")
        
        except Exception as e:
            print(f"Failed to write report: {e}")
        
        return report
    
    def generate_full_reproducibility(self):
        """Complete reproducibility workflow"""
        print("✓ Generating complete Python reproducibility package...\n")
        
        print("1. Analyzing packages...")
        analysis = self.analyze_packages()
        
        print("2. Generating reproducibility report...")
        report = self.generate_reproducibility_report()
        
        print("3. Generating requirements.txt...")
        self.generate_requirements()
        
        print("4. Generating install script...")
        self.generate_install_script()
        
        print("5. Package summary:")
        self.print_package_summary(analysis)
        
        print("\n✓ Reproducibility package complete!")
        print("Files created:")
        print("  - python_reproducibility_report_*.json")
        print("  - requirements.txt")
        print("  - install_packages.py")
        print("\nTo reproduce this environment:")
        print("  pip install -r requirements.txt")
        print("  # or")
        print("  python install_packages.py")
        
        return {
            "analysis": analysis,
            "report": report
        }
    
    def setup_project(self, project_dir=None, force=False):
        """
        Setup project with trackpy
        
        Creates py_tools/ directory and trackpy_startup.py
        
        Args:
            project_dir: Project directory (default: current directory)
            force: If True, overwrites existing files without asking
        """
        if project_dir is None:
            project_dir = os.getcwd()
        
        print("\n" + "=" * 50)
        print(" trackpy - Project Setup")
        print("=" * 50 + "\n")
        
        # Create py_tools/ directory
        py_tools_dir = os.path.join(project_dir, "py_tools")
        if not os.path.exists(py_tools_dir):
            os.makedirs(py_tools_dir, exist_ok=True)
            print(f"✓ Created directory: py_tools/")
        else:
            print(f"✓ Directory already exists: py_tools/")
        
        # Create python_libs/ directory
        python_libs_dir = os.path.join(project_dir, "python_libs")
        if not os.path.exists(python_libs_dir):
            os.makedirs(python_libs_dir, exist_ok=True)
            print(f"✓ Created directory: python_libs/")
        else:
            print(f"✓ Directory already exists: python_libs/")
        
        # Check if track.py exists in py_tools/
        track_file = os.path.join(py_tools_dir, "track.py")
        if not os.path.exists(track_file):
            print("\nNote: Copy track.py to py_tools/ directory")
        
        print("\nSetup complete!")
        print("=" * 50)
        print("Project structure:")
        print("  py_tools/               - Module directory")
        print("  python_libs/            - Project-local packages")
        print("  run_ipython.sh          - IPython launcher")
        print("\nNext steps:")
        print("  1. Use ./run_ipython.sh to start IPython")
        print("  2. Install packages with trackpy.install_pip() etc.")
        print("  3. Use trackpy.help() for available functions")
    
    def help(self, use_pager=True):
        """
        Display help information for trackpy functions
        
        Args:
            use_pager: Use pager for long output (default: True)
        """
        help_text = []
        help_text.append("\n" + "=" * 60)
        help_text.append(" TRACKPY - HELP GUIDE")
        help_text.append("=" * 60 + "\n")
        
        help_text.append("INSTALLATION FUNCTIONS:")
        help_text.append("-" * 40)
        
        help_text.append("trackpy.install_tracked() - Install packages with tracking")
        help_text.append("  Examples:")
        help_text.append('    trackpy.install_tracked("numpy", method="pip")')
        help_text.append('    trackpy.install_tracked(["pandas", "matplotlib"], method="pip")')
        help_text.append('    trackpy.install_tracked("git+https://github.com/user/repo.git", method="git")')
        help_text.append("")
        
        help_text.append("trackpy.install_pip() - Install from PyPI")
        help_text.append("  Examples:")
        help_text.append('    trackpy.install_pip("numpy")')
        help_text.append('    trackpy.install_pip(["pandas", "scipy", "matplotlib"])')
        help_text.append("")
        
        help_text.append("trackpy.install_git() - Install from git repository")
        help_text.append("  Examples:")
        help_text.append('    trackpy.install_git("git+https://github.com/user/repo.git")')
        help_text.append('    trackpy.install_git("git+https://github.com/user/repo.git@branch")')
        help_text.append("")
        
        help_text.append("ANALYSIS & HISTORY FUNCTIONS:")
        help_text.append("-" * 40)
        
        help_text.append("trackpy.show_install_history() - View installation history")
        help_text.append("  Examples:")
        help_text.append("    trackpy.show_install_history()  # Show all")
        help_text.append("    trackpy.show_install_history(recent=5)  # Last 5 entries")
        help_text.append('    trackpy.show_install_history(method="pip")  # pip only')
        help_text.append('    trackpy.show_install_history(format_type="table")  # Table view')
        help_text.append('    trackpy.show_install_history(format_type="tsv", output_file="history.tsv")')
        help_text.append("")
        
        help_text.append("trackpy.analyze_packages() - Analyze installed packages")
        help_text.append("  Examples:")
        help_text.append("    analysis = trackpy.analyze_packages()")
        help_text.append("    analysis['manually_installed']  # Explicitly installed")
        help_text.append("    analysis['dependencies']        # Auto-installed")
        help_text.append("")
        
        help_text.append("trackpy.print_package_summary() - Print analysis summary")
        help_text.append("  Examples:")
        help_text.append("    trackpy.print_package_summary()")
        help_text.append('    trackpy.print_package_summary(format_type="table")')
        help_text.append('    trackpy.print_package_summary(format_type="tsv", output_file="packages.tsv")')
        help_text.append("    analysis = trackpy.analyze_packages()")
        help_text.append("    trackpy.print_package_summary(analysis)")
        help_text.append("")
        
        help_text.append("REPRODUCIBILITY FUNCTIONS:")
        help_text.append("-" * 40)
        
        help_text.append("trackpy.generate_requirements() - Create requirements.txt")
        help_text.append("  Examples:")
        help_text.append("    trackpy.generate_requirements()")
        help_text.append("    trackpy.generate_requirements(include_dependencies=True)")
        help_text.append('    trackpy.generate_requirements(output_file="my_requirements.txt")')
        help_text.append("")
        
        help_text.append("trackpy.generate_install_script() - Create install script")
        help_text.append("  Examples:")
        help_text.append("    trackpy.generate_install_script()")
        help_text.append("    trackpy.generate_install_script(include_dependencies=True)")
        help_text.append('    trackpy.generate_install_script(output_file="my_install.py")')
        help_text.append("")
        
        help_text.append("trackpy.generate_container_install_script() - Container-ready script")
        help_text.append("  Examples:")
        help_text.append("    trackpy.generate_container_install_script()")
        help_text.append('    trackpy.generate_container_install_script(format_type="singularity_post")')
        help_text.append("    trackpy.generate_container_install_script(include_dependencies=True)")
        help_text.append("")
        
        help_text.append("trackpy.generate_reproducibility_report() - Detailed JSON report")
        help_text.append("  Examples:")
        help_text.append("    trackpy.generate_reproducibility_report()")
        help_text.append('    trackpy.generate_reproducibility_report("my_report.json")')
        help_text.append("")
        
        help_text.append("trackpy.generate_full_reproducibility() - Complete workflow")
        help_text.append("  Examples:")
        help_text.append("    result = trackpy.generate_full_reproducibility()")
        help_text.append("    # Creates analysis, report, requirements.txt, and install script")
        help_text.append("")
        
        help_text.append("UTILITY FUNCTIONS:")
        help_text.append("-" * 40)
        
        help_text.append("trackpy.setup_project() - Initialize project structure")
        help_text.append("  Examples:")
        help_text.append("    trackpy.setup_project()")
        help_text.append("    trackpy.setup_project(force=True)")
        help_text.append("")
        
        help_text.append("WORKFLOW EXAMPLES:")
        help_text.append("-" * 40)
        help_text.append("1. Track new installations:")
        help_text.append('   trackpy.install_pip("numpy")')
        help_text.append('   trackpy.install_pip(["pandas", "matplotlib"])')
        help_text.append("")
        
        help_text.append("2. Analyze and reproduce environment:")
        help_text.append("   trackpy.analyze_packages()")
        help_text.append("   trackpy.generate_requirements(include_dependencies=True)")
        help_text.append("")
        
        help_text.append("3. Full reproducibility package:")
        help_text.append("   trackpy.generate_full_reproducibility()")
        help_text.append("   # Then run: pip install -r requirements.txt")
        help_text.append("")
        
        help_text.append("KEY FEATURES:")
        help_text.append("-" * 40)
        help_text.append("+ Tracks installations in .python_install_history.json")
        help_text.append("+ Separates primary packages from dependencies")
        help_text.append("+ Supports pip, git repositories")
        help_text.append("+ Generates reproducible requirements.txt and install scripts")
        help_text.append("+ Creates container-ready installation commands")
        help_text.append("+ Maintains project-local library in python_libs/")
        help_text.append("")
        
        help_text.append("=" * 60)
        
        # Display with pager or print directly
        full_text = "\n".join(help_text)
        
        if use_pager:
            try:
                import pydoc
                pydoc.pager(full_text)
            except Exception:
                # Fallback to simple pagination if pydoc fails
                self._simple_pager(help_text)
        else:
            print(full_text)
    
    def _display_output(self, text, use_pager=True):
        """
        Display text output with optional paging
        
        Args:
            text: Text to display
            use_pager: Use pager for long output
        """
        if use_pager and text.count('\n') > 30:  # Only page if > 30 lines
            try:
                import pydoc
                pydoc.pager(text)
            except Exception:
                # Fallback to simple pagination
                lines = text.split('\n')
                self._simple_pager(lines)
        else:
            print(text)
    
    def _simple_pager(self, lines, lines_per_page=20):
        """Simple line-by-line pager for help text"""
        try:
            for i, line in enumerate(lines, 1):
                print(line)
                if i % lines_per_page == 0 and i < len(lines):
                    try:
                        response = input("\n--- Press Enter for more, 'q' to quit --- ")
                        if response.lower() == 'q':
                            print("\n(Help display interrupted)")
                            break
                    except (KeyboardInterrupt, EOFError):
                        print("\n(Help display interrupted)")
                        break
        except Exception as e:
            # If anything fails, just print everything
            print("\n".join(lines))
    
    # Convenience wrapper functions
    def install_pip(self, packages, options=None):
        """Install packages from PyPI"""
        return self.install_tracked(packages, method="pip", options=options)
    
    def install_git(self, url, options=None):
        """Install package from git repository"""
        return self.install_tracked(url, method="git", options=options)
    
    def install_conda(self, packages, options=None):
        """Install packages using conda (if available)"""
        return self.install_tracked(packages, method="conda", options=options)


# Create global trackpy instance
trackpy = TrackPy()

# Make trackpy available in global namespace
globals()['trackpy'] = trackpy

print("✓ trackpy module loaded")
