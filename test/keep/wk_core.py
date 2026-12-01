"""Define a wrapper to run python scripts."""

import os
import shutil
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import tomllib

# Special keyword in python_location lists: search upward from the script for a venv
VENV_KEYWORD = ":venv:"

# Directories to skip during recursive folder scan
_SKIP_DIRS = {
    ".venv",
    "venv",
    "env",
    ".env",
    "site-packages",
    "dist-packages",
    "__pycache__",
    ".tox",
    ".mypy_cache",
    ".git",
    "node_modules",
    ".eggs",
    "build",
    "dist",
}


# wk-owned flags — only consumed when they appear *before* the command keyword
_WK_FLAGS = frozenset({
    "--all", "--dry-run", "-v", "--verbose", "-i", "--info", "-h", "--help",
})


def _iter_py_files(base_dir: Path) -> Iterator[Path]:
    """Walk base_dir recursively, skipping noise directories."""
    for entry in base_dir.iterdir():
        if entry.is_dir():
            if entry.name not in _SKIP_DIRS and not entry.name.startswith("."):
                yield from _iter_py_files(entry)
        elif entry.suffix == ".py" and entry.name != "__init__.py":
            yield entry


def expand_path(path_str: str | None) -> str:
    """Expand ~ and environment variables in a path string."""
    if not path_str:
        return ""
    return os.path.expandvars(str(Path(path_str).expanduser()))


def _find_venv_python(script_path: Path) -> str | None:
    """Walk upward from script_path looking for a venv or .venv directory.

    Returns the path to the Python executable inside the first one found,
    or None if no virtual environment is discovered.
    """
    bin_dir = "Scripts" if sys.platform == "win32" else "bin"
    search = script_path.parent.resolve()
    while True:
        for venv_name in ("venv", ".venv"):
            venv_dir = search / venv_name
            if venv_dir.is_dir():
                for py_name in ("python3", "python", "python.exe"):
                    candidate = venv_dir / bin_dir / py_name
                    if candidate.is_file():
                        return str(candidate)
        if search == search.parent:
            break
        search = search.parent
    return None


def resolve_python(python_spec: str | list[str], script_path: Path) -> str:
    """Resolve a python_location spec (str or list) to an executable path.

    Items in the list are tried in order; the first match wins.
    The special keyword ':venv:' triggers an upward search from the script
    directory for a venv or .venv virtual environment.
    Falls back to the system python3 / python if nothing matches.
    """
    items = python_spec if isinstance(python_spec, list) else [python_spec]
    for item in items:
        if item == VENV_KEYWORD:
            found = _find_venv_python(script_path)
            if found:
                return found
        else:
            expanded = expand_path(item)
            resolved = shutil.which(expanded)
            if resolved:
                return resolved
            p = Path(expanded)
            if p.is_file() and os.access(p, os.X_OK):
                return str(p)
    return shutil.which("python3") or shutil.which("python") or "python"


def _process_folders(
    folders: list[str], def_py_spec: list[str], commands: dict[str, Any],
) -> None:
    """Recursively scan defined folders for discoverable scripts."""
    for folder in folders:
        base_dir = Path(expand_path(folder))
        if not base_dir.is_dir():
            continue
        for py_file in _iter_py_files(base_dir):
            key = py_file.stem.replace("_", "-")
            if key in commands:
                existing = commands[key]["path"]
                print(
                    f"Warning: name conflict '{key}' — '{existing}' vs '{py_file}'. "
                    f"Rename one of them. Keeping the first.",
                    file=sys.stderr,
                )
                continue
            commands[key] = {
                "path": str(py_file),
                "method": "direct",
                "python": def_py_spec,
            }


def _process_explicit(
    explicit: dict[str, Any], def_py_spec: list[str], commands: dict[str, Any],
) -> None:
    """Parse explicitly declared commands from the configuration file."""
    for key, val in explicit.items():
        raw_path = val.get("path", "")
        if not raw_path:
            continue

        abs_path = Path(expand_path(raw_path))
        base_name = abs_path.stem.replace("_", "-")
        discovered_name = base_name in commands and base_name != key

        py_val = val.get("python", def_py_spec)
        commands[key] = {
            "path": str(abs_path),
            "method": val.get("method", "direct"),
            "python": py_val if isinstance(py_val, list) else [py_val],
        }
        if discovered_name:
            commands[base_name] = {**commands[key], "alias_of": key}


def _process_overrides(overrides: dict[str, Any], commands: dict[str, Any]) -> None:
    """Apply specific runtime methods or python spec overrides."""
    for key, val in overrides.items():
        if val is None or key not in commands:
            continue
        if "method" in val:
            commands[key]["method"] = val["method"]
        if "python" in val:
            py_val = val["python"]
            commands[key]["python"] = py_val if isinstance(py_val, list) else [py_val]


def _process_aliases(aliases: dict[str, str], commands: dict[str, Any]) -> None:
    """Map operational command aliases to target descriptors."""
    for alias, target in aliases.items():
        if target in commands:
            commands[alias] = dict(commands[target])
            commands[alias]["alias_of"] = commands[target].get("alias_of", target)


def _process_hidden(hidden: list[str], commands: dict[str, Any]) -> None:
    """Mark configured commands to omit from default listings and completion."""
    for key in hidden:
        if key in commands:
            commands[key]["_hidden"] = True


def load_config() -> dict[str, Any]:
    """Load the TOML configuration and build the command dictionary."""
    config_file = Path.home() / ".wk_config.toml"
    if not config_file.is_file():
        print(f"Config file not found: {config_file}", file=sys.stderr)
        sys.exit(1)

    with config_file.open("rb") as f:
        config = tomllib.load(f)

    settings = config.get("settings", {})
    raw_py = settings.get("python") or "python"
    def_py_spec = raw_py if isinstance(raw_py, list) else [raw_py]

    commands: dict[str, Any] = {}
    _process_folders(config.get("folders", []), def_py_spec, commands)
    _process_explicit(config.get("explicit", {}), def_py_spec, commands)
    _process_overrides(config.get("overrides", {}), commands)
    _process_aliases(config.get("aliases", {}), commands)
    _process_hidden(config.get("hidden", {}).get("commands", []), commands)

    return commands


def run_pym(script_dict: dict[str, Any], dry_run: bool, script_args: list[str]) -> None:  # noqa: FBT001
    """Run the script as a module if 'src' is found in the path hierarchy."""
    abs_script = Path(script_dict["path"]).resolve()
    python_bin = resolve_python(script_dict["python"], abs_script)

    pkg_root = abs_script
    found_src = False

    while pkg_root != pkg_root.parent:
        if pkg_root.name == "src":
            found_src = True
            break
        pkg_root = pkg_root.parent

    env = os.environ.copy()

    if found_src:
        module_path = abs_script.relative_to(pkg_root).with_suffix("")
        module_str = str(module_path).replace(os.sep, ".")
        curr_pythonpath = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = (
            f"{pkg_root}{os.pathsep}{curr_pythonpath}"
            if curr_pythonpath
            else str(pkg_root)
        )
        cmd = [python_bin, "-m", module_str, *script_args]
    else:
        parent_dir = abs_script.parent
        curr_pythonpath = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = (
            f"{parent_dir}{os.pathsep}{curr_pythonpath}"
            if curr_pythonpath
            else str(parent_dir)
        )
        cmd = [python_bin, str(abs_script), *script_args]

    if dry_run:
        env_str = f'PYTHONPATH="{env["PYTHONPATH"]}" '
        print(
            f"++ {env_str}" + " ".join(f'"{c}"' if " " in c else c for c in cmd),
            file=sys.stderr,
        )
        return

    subprocess.run(cmd, env=env, check=False)  # noqa: S603


def run_bash(
    script_dict: dict[str, Any], dry_run: bool, script_args: list[str],
) -> None:
    """Run a bash script explicitly using the system bash interpreter."""
    abs_script = Path(script_dict["path"]).resolve()
    bash_bin = shutil.which("bash") or "bash"
    cmd = [bash_bin, str(abs_script), *script_args]

    if dry_run:
        print(
            "++ " + " ".join(f'"{c}"' if " " in c else c for c in cmd),
            file=sys.stderr,
        )
        return

    subprocess.run(cmd, check=False)  # noqa: S603


def print_commands(
    commands: dict[str, Any],
    *,
    verbose: bool = False,
    show_hidden: bool = False,
) -> None:
    """List commands with aliases, optionally grouped by full script directory."""
    groups: dict[str, list[str]] = {}
    for key, command in commands.items():
        if command.get("_hidden") and not show_hidden:
            continue
        target = command.get("alias_of", key)
        groups.setdefault(target, []).append(key)

    folders: dict[str, list[str]] = {}
    for target in sorted(groups):
        names = groups[target]
        primary = (
            target
            if target in names
            else max(names, key=lambda name: (len(name), name))
        )
        aliases = sorted(name for name in names if name != primary)
        label = f"{primary} ({', '.join(aliases)})" if aliases else primary
        if verbose and not Path(commands[primary]["path"]).is_file():
            label += " [MISSING]"
        folder = (
            str(Path(commands[primary]["path"]).resolve().parent) if verbose else ""
        )
        folders.setdefault(folder, []).append(label)

    print("Available commands:")
    for folder in sorted(folders):
        if verbose:
            print(f"\n{folder}:")
        for label in folders[folder]:
            print(f"  {label}")


def print_help(commands: dict[str, Any]) -> None:
    """Print usage information and list of registered commands."""
    config_file = Path.home() / ".wk_config.toml"
    print(
        "Usage: wk [--all] [--dry-run] [-v] <command> [args...]\n"
        "       wk -h | --help\n"
        "\n"
        "Flags:\n"
        "  --all          Include hidden commands in the listing.\n"
        "  --dry-run      Print the resolved command without executing it.\n"
        "  -v, --verbose  Group the listing by full script directory, or show\n"
        "                 command details (path, python, method) before running.\n"
        "  -i, --info     Show command details and exit without running.\n"
        "  -h, --help     Show this help message.\n"
        "\n"
        f"Config file: {config_file}\n"
        f"Commands registered: {len(commands)}\n"
        "\n"
        "Run 'wk' to list commands and aliases; 'wk --all' includes hidden "
        "commands; 'wk -v' includes directories.",
    )


def print_command_info(key: str, script_dict: dict[str, Any]) -> None:
    """Print details (path, interpreter/python, method) for a single command."""
    method = script_dict["method"]

    if method == "bash":
        bash_bin = shutil.which("bash") or "bash"
        print(
            f"Command  : {key}\n"
            f"  Path     : {script_dict['path']}\n"
            f"  Resolved : {bash_bin}\n"
            f"  Method   : {method}",
        )
    else:
        py_spec = script_dict["python"]
        py_display = " → ".join(py_spec) if isinstance(py_spec, list) else py_spec
        resolved = resolve_python(py_spec, Path(script_dict["path"]).resolve())
        print(
            f"Command  : {key}\n"
            f"  Path     : {script_dict['path']}\n"
            f"  Python   : {py_display}\n"
            f"  Resolved : {resolved}\n"
            f"  Method   : {method}",
        )


def _handle_autocomplete(args: list[str]) -> None:
    """Process autocompletion requests early."""
    if "--_complete" in args:
        commands = load_config()
        show_hidden = "--all" in args
        print(" ".join(
            key for key, command in commands.items()
            if show_hidden or not command.get("_hidden")
        ))
        sys.exit(0)


def _handle_argcomplete(args: list[str]) -> None:
    """Delegate argument completion to a registered argcomplete-enabled script."""
    if len(args) < 2 or args[0] != "--_complete-args":
        return

    commands = load_config()
    key = args[1]
    script_dict = commands.get(key)
    if script_dict is None or script_dict["method"] == "bash":
        sys.exit(0)

    abs_script = Path(script_dict["path"]).resolve()
    if not abs_script.is_file():
        sys.exit(0)
    with abs_script.open("rb") as script_file:
        if b"PYTHON_ARGCOMPLETE_OK" not in script_file.read(1024):
            sys.exit(0)

    if "COMP_LINE" not in os.environ or "COMP_POINT" not in os.environ:
        sys.exit(0)
    try:
        os.fstat(8)
    except OSError:
        sys.exit(0)

    python_bin = resolve_python(script_dict["python"], abs_script)
    script_args = args[2:]
    env = os.environ.copy()
    env["_ARGCOMPLETE"] = "1"
    env["_ARGCOMPLETE_IFS"] = "\013"
    env["_ARGCOMPLETE_SHELL"] = "bash"

    if script_dict["method"] == "pym":
        pkg_root = abs_script
        while pkg_root != pkg_root.parent and pkg_root.name != "src":
            pkg_root = pkg_root.parent
        if pkg_root.name != "src":
            sys.exit(0)
        module_path = abs_script.relative_to(pkg_root).with_suffix("")
        module_str = str(module_path).replace(os.sep, ".")
        curr_pythonpath = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = (
            f"{pkg_root}{os.pathsep}{curr_pythonpath}"
            if curr_pythonpath
            else str(pkg_root)
        )
        cmd = [python_bin, "-m", module_str, *script_args]
    else:
        parent_dir = abs_script.parent
        curr_pythonpath = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = (
            f"{parent_dir}{os.pathsep}{curr_pythonpath}"
            if curr_pythonpath
            else str(parent_dir)
        )
        cmd = [python_bin, str(abs_script), *script_args]

    subprocess.run(cmd, env=env, check=False, pass_fds=(8,))  # noqa: S603
    sys.exit(0)


def _handle_resolve_python(args: list[str]) -> None:
    """Handle internal diagnostic path evaluation commands."""
    if len(args) >= 2 and args[0] == "--_resolve-python":  # noqa: PLR2004
        script_path = Path(args[1]).resolve()
        commands = load_config()
        spec = None
        for cmd in commands.values():
            if Path(cmd["path"]).resolve() == script_path:
                spec = cmd["python"]
                break
        if spec is None:
            config_file = Path.home() / ".wk_config.toml"
            with config_file.open("rb") as f:
                cfg = tomllib.load(f)
            raw = cfg.get("settings", {}).get("python") or "python"
            spec = raw if isinstance(raw, list) else [raw]
        print(resolve_python(spec, script_path))
        sys.exit(0)


def _consume_flags(args: list[str]) -> tuple[bool, bool, bool, bool]:
    """Parse and consume leading wrapper execution flags."""
    dry_run = False
    verbose = False
    info_only = False
    show_hidden = False

    while args and args[0] in _WK_FLAGS:
        flag = args.pop(0)
        if flag == "--all":
            show_hidden = True
        elif flag == "--dry-run":
            dry_run = True
        elif flag in ("-v", "--verbose"):
            verbose = True
        elif flag in ("-i", "--info"):
            info_only = True
        elif flag in ("-h", "--help"):
            commands = load_config()
            print_help(commands)
            sys.exit(0)

    return dry_run, verbose, info_only, show_hidden


def _dispatch_command(
    key: str,
    script_dict: dict[str, Any],
    dry_run: bool,
    verbose: bool,
    info_only: bool,
    args: list[str],
) -> None:
    """Dispatch tracking profiles and execute the matched command payload."""
    if info_only:
        print_command_info(key, script_dict)
        sys.exit(0)

    if verbose:
        print_command_info(key, script_dict)
        print()

    if script_dict["method"] == "pym":
        run_pym(script_dict, dry_run, args)
    elif script_dict["method"] == "bash":
        run_bash(script_dict, dry_run, args)
    else:
        abs_script = Path(script_dict["path"]).resolve()
        python_bin = resolve_python(script_dict["python"], abs_script)
        cmd = [python_bin, script_dict["path"], *args]
        if dry_run:
            print(
                "++ " + " ".join(f'"{c}"' if " " in c else c for c in cmd),
                file=sys.stderr,
            )
        else:
            subprocess.run(cmd, check=False)  # noqa: S603


def main() -> None:
    """Parse CLI arguments and dispatch to the appropriate registered command."""
    args = sys.argv[1:]

    _handle_autocomplete(args)
    _handle_argcomplete(args)
    _handle_resolve_python(args)

    dry_run, verbose, info_only, show_hidden = _consume_flags(args)

    commands = load_config()

    if not args:
        print_commands(commands, verbose=verbose, show_hidden=show_hidden)
        sys.exit(0)

    key = args.pop(0)

    if key not in commands:
        print(f"Script '{key}' not found.", file=sys.stderr)
        sys.exit(1)

    _dispatch_command(key, commands[key], dry_run, verbose, info_only, args)


if __name__ == "__main__":
    main()
