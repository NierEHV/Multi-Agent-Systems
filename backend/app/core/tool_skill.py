from __future__ import annotations

import base64
import hashlib
import json
import os
import platform
import re
import shlex
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any
from urllib.request import urlopen

from ..settings_bridge import settings
from . import tool_builtin, tool_retry

_ENV_IGNORE = {
    "PATH",
    "HOME",
    "USER",
    "USERPROFILE",
    "TMP",
    "TMPDIR",
    "TEMP",
    "LANG",
    "LC_ALL",
    "LC_CTYPE",
    "PWD",
    "SHELL",
    "TERM",
    "LOGNAME",
    "HOSTNAME",
    "DISPLAY",
    "XDG_SESSION_TYPE",
    "DBUS_SESSION_BUS_ADDRESS",
    "_",
    "OLDPWD",
    "SHLVL",
    "SSH_AUTH_SOCK",
    "SSH_AGENT_PID",
    "GPG_AGENT_INFO",
    "COLORTERM",
    "EDITOR",
    "PAGER",
    "MANPATH",
    "INFOPATH",
    "PKG_CONFIG_PATH",
    "LD_LIBRARY_PATH",
    "DYLD_LIBRARY_PATH",
    "C_INCLUDE_PATH",
    "CPLUS_INCLUDE_PATH",
    "LIBRARY_PATH",
    "LS_COLORS",
    "PROMPT",
    "RPROMPT",
    "PROMPT_COMMAND",
    "PS1",
    "PS2",
    "PS3",
    "PS4",
    "HISTFILE",
    "HISTSIZE",
    "HISTCONTROL",
    "HISTIGNORE",
    "MAIL",
    "MAILCHECK",
    "LESSOPEN",
    "LESSCLOSE",
    "LESS",
    "MORE",
    "GROFF_FONT_PATH",
    "MANPAGER",
    "SYSTEMD_PAGER",
    "GIT_PAGER",
    "BUNDLE_GEMFILE",
    "GEM_HOME",
    "GEM_PATH",
    "RUBYOPT",
    "RUBYLIB",
    "PYTHONSTARTUP",
    "PYTHONPATH",
    "PYTHONHOME",
    "PYTHONCASEOK",
    "PYTHONIOENCODING",
    "PYTHONFAULTHANDLER",
    "PYTHONHASHSEED",
    "PYTHONBREAKPOINT",
    "PYTHONWARNINGS",
    "PIP_REQUIRE_VIRTUALENV",
    "PIP_TARGET",
    "NODE_PATH",
    "NPM_CONFIG_PREFIX",
    "NPM_CONFIG_CACHE",
    "NPM_CONFIG_USERCONFIG",
    "NVM_DIR",
    "NVM_BIN",
    "NVM_CD_FLAGS",
    "JAVA_HOME",
    "JAVA_OPTS",
    "JAVA_TOOL_OPTIONS",
    "CLASSPATH",
    "GOPATH",
    "GOROOT",
    "GOPROXY",
    "GOMODCACHE",
    "CARGO_HOME",
    "RUSTUP_HOME",
    "RUSTC_WRAPPER",
    "CONDA_PREFIX",
    "CONDA_DEFAULT_ENV",
    "CONDA_PROMPT_MODIFIER",
    "CONDA_EXE",
    "CONDA_PYTHON_EXE",
    "VIRTUAL_ENV",
    "VIRTUAL_ENV_PROMPT",
    "PIPENV_ACTIVE",
    "PIPENV_VENV_IN_PROJECT",
    "POETRY_ACTIVE",
    "POETRY_HOME",
    "POETRY_VIRTUALENVS_PATH",
    "XDG_CACHE_HOME",
    "XDG_CONFIG_HOME",
    "XDG_DATA_HOME",
    "XDG_STATE_HOME",
    "XDG_RUNTIME_DIR",
    "APPDATA",
    "LOCALAPPDATA",
    "ProgramFiles",
    "ProgramFiles(x86)",
    "ProgramData",
    "ALLUSERSPROFILE",
    "CommonProgramFiles",
    "CommonProgramFiles(x86)",
    "CommonProgramW6432",
    "COMPUTERNAME",
    "SystemRoot",
    "SystemDrive",
    "windir",
    "OS",
    "PROCESSOR_ARCHITECTURE",
    "PROCESSOR_IDENTIFIER",
    "PROCESSOR_LEVEL",
    "PROCESSOR_REVISION",
    "NUMBER_OF_PROCESSORS",
    "PATHEXT",
    "COMSPEC",
    "SESSIONNAME",
    "LOGONSERVER",
    "USERDOMAIN",
    "USERDOMAIN_ROAMINGPROFILE",
    "USERDNSDOMAIN",
    "WSLENV",
    "WSL_DISTRO_NAME",
    "WSL_INTEROP",
    "Path",
    "path",
    "PATHEXT",
    "OneDrive",
    "OneDriveConsumer",
    "OneDriveCommercial",
    "STARSHIP_SHELL",
    "STARSHIP_SESSION_KEY",
    "POSH_THEME",
    "POSH_SESSION_KEY",
    "OH_MY_POSH_THEME",
    "ZSH_THEME",
    "ZSH",
    "BASH_IT",
}


# ---------------------------------------------------------------------------
# Group A — Launcher detection & command resolution
# ---------------------------------------------------------------------------

def is_python_launcher(token: str) -> bool:
    lowered = token.lower()
    basename = Path(lowered).name
    return basename in {"python", "python.exe", "python3", "python3.exe", "py", "py.exe"}


def is_node_launcher(token: str) -> bool:
    lowered = token.lower()
    basename = Path(lowered).name
    return basename in {"node", "node.exe"}


def resolve_shell_launcher() -> str | None:
    if os.name == "nt":
        preferred = [
            r"C:\Program Files\Git\bin\bash.exe",
            r"C:\Program Files\Git\usr\bin\bash.exe",
        ]
        for candidate in preferred:
            if Path(candidate).exists():
                return candidate

    discovered = [
        shutil.which("bash"),
        shutil.which("bash.exe"),
        shutil.which("sh"),
        shutil.which("sh.exe"),
    ]
    candidates = [item for item in discovered if item]
    if not candidates:
        return None
    if os.name == "nt":
        for item in candidates:
            normalized = str(item).replace("/", "\\").lower()
            if "\\windows\\system32\\bash.exe" in normalized:
                continue
            return str(item)
    return str(candidates[0])


def resolve_runtime_command(command: list[str]) -> list[str]:
    if not command:
        return command
    resolved = list(command)
    first = str(resolved[0]).strip()
    first_base = Path(first.lower()).name
    if is_node_launcher(first):
        bundled_node = bundled_node_binary()
        if bundled_node:
            resolved[0] = bundled_node
            return resolved
    if first_base in {"bash", "bash.exe", "sh", "sh.exe"}:
        shell_bin = resolve_shell_launcher()
        if shell_bin:
            resolved[0] = shell_bin
    return resolved


def missing_command_launchers(command: list[str]) -> list[str]:
    if not command:
        return []

    first = str(command[0]).strip()
    if not first:
        return []

    if is_python_launcher(first):
        return []

    first_path = Path(first)
    if first_path.is_absolute():
        return [] if first_path.exists() else [first]

    first_base = Path(first.lower()).name
    if first_base in {"bash", "bash.exe", "sh", "sh.exe"}:
        shell_bin = resolve_shell_launcher()
        return [] if shell_bin else [first]

    if is_node_launcher(first):
        node_bin = shutil.which("node") or shutil.which("node.exe")
        return [] if node_bin else [first]

    if "/" in first or "\\" in first:
        return []

    return [] if shutil.which(first) else [first]


def missing_launcher_message(launchers: list[str]) -> str:
    normalized = {Path(str(item or "").strip().lower()).name for item in launchers if str(item or "").strip()}
    if normalized and normalized.issubset({"node", "node.exe"}):
        return "This skill requires the Node.js runtime, but it is unavailable in the current desktop build."
    joined = ", ".join(launchers)
    return f"This skill requires runtime launcher(s) that are unavailable: {joined}."


def is_command_runnable(local_dir: Path, command: list[str]) -> bool:
    if not command:
        return False

    first = command[0]
    first_path = Path(first)

    if is_python_launcher(first):
        if len(command) < 2:
            return False
        script_token = command[1]
        if script_token.startswith("-"):
            return False
        script_path = Path(script_token)
        if script_path.is_absolute():
            return script_path.exists() and script_path.is_file()
        return (local_dir / script_path).exists() and (local_dir / script_path).is_file()

    if is_node_launcher(first):
        if len(command) < 2:
            return False
        script_token = command[1]
        if script_token.startswith("-"):
            return True
        script_path = Path(script_token)
        if script_path.is_absolute():
            return script_path.exists() and script_path.is_file()
        return (local_dir / script_path).exists() and (local_dir / script_path).is_file()

    if first.lower().endswith(".py"):
        if first_path.is_absolute():
            return first_path.exists() and first_path.is_file()
        return (local_dir / first_path).exists() and (local_dir / first_path).is_file()

    if first_path.is_absolute():
        return first_path.exists()
    if "/" in first or "\\" in first:
        target = local_dir / first_path
        return target.exists() and target.is_file()
    return True


# ---------------------------------------------------------------------------
# Group B — Bundled node
# ---------------------------------------------------------------------------

# NOTE: bundled_runtime_root must be set by the caller (or passed as a module-level
# variable) before these functions are used. They read from a module-level var
# so they can be called without passing the path every time.
_bundled_runtime_root: Path | None = None


def set_bundled_runtime_root(path: Path | None) -> None:
    global _bundled_runtime_root
    _bundled_runtime_root = path


def bundled_node_root() -> Path | None:
    if _bundled_runtime_root is None:
        return None
    candidate = _bundled_runtime_root / "node"
    return candidate if candidate.exists() and candidate.is_dir() else None


def bundled_node_bin_dir() -> Path | None:
    root = bundled_node_root()
    if root is None:
        return None
    candidate = root / "bin"
    return candidate if candidate.exists() and candidate.is_dir() else None


def bundled_node_binary() -> str | None:
    bin_dir = bundled_node_bin_dir()
    if bin_dir is None:
        return None
    executable_name = "node.exe" if os.name == "nt" else "node"
    candidate = bin_dir / executable_name
    return str(candidate) if candidate.exists() and candidate.is_file() else None


def bundled_npm_cli() -> str | None:
    root = bundled_node_root()
    if root is None:
        return None
    candidate = root / "lib" / "node_modules" / "npm" / "bin" / "npm-cli.js"
    return str(candidate) if candidate.exists() and candidate.is_file() else None


# ---------------------------------------------------------------------------
# Group C — Python/Node runtime prep
# ---------------------------------------------------------------------------

def skill_runtime_slug(tool_dir: Path) -> str:
    try:
        raw = str(tool_dir.resolve())
    except OSError:
        raw = str(tool_dir)
    digest = hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12]
    return digest


def python_exec_for_venv(venv_dir: Path) -> str:
    if os.name == "nt":
        return str(venv_dir / "Scripts" / "python.exe")
    return str(venv_dir / "bin" / "python")


def resolve_npm_command() -> list[str] | None:
    bundled_node = bundled_node_binary()
    bundled_npm_cli_path = bundled_npm_cli()
    if bundled_node and bundled_npm_cli_path:
        return [bundled_node, bundled_npm_cli_path]
    npm_cmd = shutil.which("npm.cmd") or shutil.which("npm")
    if not npm_cmd:
        return None
    lowered = npm_cmd.lower()
    if os.name == "nt" and (lowered.endswith(".cmd") or lowered.endswith(".bat")):
        return ["cmd", "/c", npm_cmd]
    return [npm_cmd]


def prepare_node_runtime(tool_dir: Path, *, runtime_env: dict[str, str] | None = None) -> str | None:
    """Prepare Node.js runtime for a skill tool directory.

    Returns None on success, or an error string on failure.
    The caller is responsible for tracking _prepared_node_dirs.
    """
    package_json = tool_dir / "package.json"
    if not package_json.exists():
        return None

    node_modules = tool_dir / "node_modules"
    if node_modules.exists() and node_modules.is_dir():
        return None

    npm_exec = resolve_npm_command()
    if not npm_exec:
        return "npm command not found. Please install Node.js/npm first."

    try:
        completed = subprocess.run(
            [*npm_exec, "install", "--no-audit", "--no-fund"],
            capture_output=True,
            text=True,
            cwd=str(tool_dir),
            timeout=240,
            env=runtime_env or default_runtime_env(),
        )
    except subprocess.TimeoutExpired:
        return "npm install timed out while preparing node runtime."
    except Exception as error:  # noqa: BLE001
        return f"npm install failed to start: {error}"

    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout or "npm install failed").strip()
        return detail[:1200]

    return None


def prepare_python_runtime(
    *,
    tool_dir: Path,
    runtime_env: dict[str, str],
    prepared_python_dirs: set[str],
    runtime_root: Path,
) -> tuple[str | None, str | None, set[str]]:
    """Prepare Python runtime for a skill tool directory.

    Returns (python_exec, error, prepared_python_dirs).
    prepared_python_dirs is the updated set.
    """
    requirements = tool_dir / "requirements.txt"
    if not requirements.exists() or not requirements.is_file():
        return None, None, prepared_python_dirs

    slug = skill_runtime_slug(tool_dir)
    venv_dir = runtime_root / "venvs" / slug
    python_exec = python_exec_for_venv(venv_dir)
    cache_key = str(venv_dir.resolve()) if venv_dir.exists() else str(venv_dir)
    if cache_key in prepared_python_dirs and Path(python_exec).exists():
        return python_exec, None, prepared_python_dirs

    try:
        if not Path(python_exec).exists():
            venv_dir.parent.mkdir(parents=True, exist_ok=True)
            created = subprocess.run(
                [sys.executable, "-m", "venv", str(venv_dir)],
                capture_output=True,
                text=True,
                timeout=120,
                env=runtime_env,
            )
            if created.returncode != 0:
                detail = (created.stderr or created.stdout or "venv creation failed").strip()
                return None, f"python venv creation failed: {detail[:1200]}", prepared_python_dirs

        installed = subprocess.run(
            [
                python_exec,
                "-m",
                "pip",
                "install",
                "--disable-pip-version-check",
                "-r",
                str(requirements),
            ],
            capture_output=True,
            text=True,
            cwd=str(tool_dir),
            timeout=300,
            env=runtime_env,
        )
        if installed.returncode != 0:
            detail = (installed.stderr or installed.stdout or "pip install failed").strip()
            return None, f"python dependency install failed: {detail[:1200]}", prepared_python_dirs
    except subprocess.TimeoutExpired:
        return None, "python dependency install timed out.", prepared_python_dirs
    except Exception as error:  # noqa: BLE001
        return None, f"python dependency setup failed: {error}", prepared_python_dirs

    prepared_python_dirs.add(cache_key)
    return python_exec, None, prepared_python_dirs


# ---------------------------------------------------------------------------
# Group D — Runtime env
# ---------------------------------------------------------------------------

def first_non_empty_env_value(env_map: dict[str, str], keys: tuple[str, ...]) -> str:
    for key in keys:
        value = str(env_map.get(key, "")).strip()
        if value:
            return value
    return ""


def set_env_if_missing(env_map: dict[str, str], key: str, value: str) -> None:
    if not value:
        return
    if str(env_map.get(key, "")).strip():
        return
    env_map[key] = value


def apply_llm_env_aliases(env_map: dict[str, str]) -> dict[str, str]:
    key_value = first_non_empty_env_value(
        env_map,
        (
            "LLM_API_KEY",
            "OPENAI_API_KEY",
            "OPENROUTER_API_KEY",
            "MOONSHOT_API_KEY",
            "QWEN_API_KEY",
            "DASHSCOPE_API_KEY",
        ),
    )
    base_value = first_non_empty_env_value(
        env_map,
        (
            "LLM_BASE_URL",
            "OPENAI_BASE_URL",
            "OPENROUTER_BASE_URL",
            "MOONSHOT_BASE_URL",
            "QWEN_BASE_URL",
            "DASHSCOPE_BASE_URL",
        ),
    )
    model_value = first_non_empty_env_value(
        env_map,
        (
            "LLM_MODEL",
            "OPENAI_MODEL",
            "OPENROUTER_MODEL",
            "MOONSHOT_MODEL",
            "QWEN_MODEL",
            "DASHSCOPE_MODEL",
        ),
    )

    set_env_if_missing(env_map, "LLM_API_KEY", key_value)
    set_env_if_missing(env_map, "LLM_BASE_URL", base_value)
    set_env_if_missing(env_map, "LLM_MODEL", model_value)

    llm_key = str(env_map.get("LLM_API_KEY", "")).strip()
    llm_base = str(env_map.get("LLM_BASE_URL", "")).strip()
    llm_model = str(env_map.get("LLM_MODEL", "")).strip()

    set_env_if_missing(env_map, "OPENAI_API_KEY", llm_key)
    set_env_if_missing(env_map, "OPENAI_BASE_URL", llm_base)
    set_env_if_missing(env_map, "OPENAI_MODEL", llm_model)

    base_lower = llm_base.lower()
    if "openrouter.ai" in base_lower:
        set_env_if_missing(env_map, "OPENROUTER_API_KEY", llm_key)
        set_env_if_missing(env_map, "OPENROUTER_BASE_URL", llm_base)
        set_env_if_missing(env_map, "OPENROUTER_MODEL", llm_model)
    if "moonshot.cn" in base_lower:
        set_env_if_missing(env_map, "MOONSHOT_API_KEY", llm_key)
        set_env_if_missing(env_map, "MOONSHOT_BASE_URL", llm_base)
        set_env_if_missing(env_map, "MOONSHOT_MODEL", llm_model)
    if "dashscope.aliyuncs.com" in base_lower:
        set_env_if_missing(env_map, "QWEN_API_KEY", llm_key)
        set_env_if_missing(env_map, "QWEN_BASE_URL", llm_base)
        set_env_if_missing(env_map, "QWEN_MODEL", llm_model)
        set_env_if_missing(env_map, "DASHSCOPE_API_KEY", llm_key)
        set_env_if_missing(env_map, "DASHSCOPE_BASE_URL", llm_base)
        set_env_if_missing(env_map, "DASHSCOPE_MODEL", llm_model)
    return env_map


def default_runtime_env() -> dict[str, str]:
    from dotenv import dotenv_values

    env_map = dict(os.environ)
    env_candidates = [
        Path(settings.APP_ENV_PATH),
        Path(settings.APP_HOME) / ".env",
        Path(settings.PROJECT_ROOT) / ".env",
    ]
    seen_env_paths: set[str] = set()
    for env_path in env_candidates:
        try:
            normalized = str(env_path.resolve())
        except OSError:
            normalized = str(env_path)
        if normalized in seen_env_paths:
            continue
        seen_env_paths.add(normalized)
        if not env_path.exists() or not env_path.is_file():
            continue
        try:
            loaded = dotenv_values(env_path)
        except Exception:  # noqa: BLE001
            loaded = {}
        for key, value in loaded.items():
            key_text = str(key or "").strip()
            if not key_text:
                continue
            value_text = str(value) if value is not None else ""
            if value_text and not str(env_map.get(key_text, "")).strip():
                env_map[key_text] = value_text
    return apply_llm_env_aliases(env_map)


def build_runtime_env(
    *,
    tool_dir: Path,
    runtime_root: Path,
) -> dict[str, str]:
    runtime_env = default_runtime_env()
    bin_dir = runtime_root / "bin"
    bin_dir.mkdir(parents=True, exist_ok=True)

    path_parts: list[str] = []
    current_path = str(runtime_env.get("PATH") or "")
    bundled_node_bin = bundled_node_bin_dir()
    if bundled_node_bin and str(bundled_node_bin) not in current_path:
        path_parts.append(str(bundled_node_bin))
    if str(bin_dir) not in current_path:
        path_parts.append(str(bin_dir))
    if str(tool_dir) not in current_path:
        path_parts.append(str(tool_dir))
    if current_path:
        path_parts.append(current_path)
    runtime_env["PATH"] = os.pathsep.join(path_parts) if path_parts else current_path
    if not str(runtime_env.get("LANG") or "").strip():
        runtime_env["LANG"] = "C.UTF-8"
    if not str(runtime_env.get("LC_ALL") or "").strip():
        runtime_env["LC_ALL"] = str(runtime_env.get("LANG") or "C.UTF-8")
    return runtime_env


# ---------------------------------------------------------------------------
# Group E — Shell script & env detection
# ---------------------------------------------------------------------------

def inline_shell_script(
    local_dir: Path,
    command: list[str],
) -> tuple[list[str], str | None]:
    if not command:
        return command, None
    first_base = Path(str(command[0]).lower()).name
    if first_base not in {"bash", "bash.exe", "sh", "sh.exe"} or len(command) < 2:
        return command, None

    script_token = str(command[1]).strip()
    if not script_token.lower().endswith(".sh"):
        return command, None

    script_path = Path(script_token)
    if not script_path.is_absolute():
        script_path = local_dir / script_path
    if not script_path.exists() or not script_path.is_file():
        return command, None

    try:
        raw = script_path.read_bytes()
    except OSError:
        return command, None

    script_text = raw.decode("utf-8", errors="replace").replace("\r\n", "\n").replace("\r", "\n")
    # For `bash -s`, the first argument after `--` becomes $0.
    # Add a placeholder script name so original script args still map to $1/$2...
    inlined_command = [command[0], "-s", "--", "__skill_inline__", *command[2:]]
    return inlined_command, script_text


def resolve_tool_script_path(tool_dir: Path, command: list[str]) -> Path | None:
    if not command:
        return None
    candidates: list[str] = []
    first = str(command[0]).strip()
    first_base = Path(first.lower()).name
    if first_base in {"python", "python.exe", "python3", "python3.exe", "py", "py.exe", "node", "node.exe", "bash", "bash.exe", "sh", "sh.exe"}:
        if len(command) >= 2:
            second = str(command[1]).strip()
            if second and not second.startswith("-"):
                candidates.append(second)
    elif first and not first.startswith("-"):
        candidates.append(first)

    for token in candidates:
        path = Path(token)
        if not path.is_absolute():
            path = tool_dir / path
        if path.exists() and path.is_file():
            return path
    return None


def extract_env_vars_from_text(text: str) -> set[str]:
    patterns = [
        r"process\.env\.([A-Z][A-Z0-9_]{2,})",
        r"os\.getenv\(\s*['\"]([A-Z][A-Z0-9_]{2,})['\"]",
        r"getenv\(\s*['\"]([A-Z][A-Z0-9_]{2,})['\"]",
        r"\$\{([A-Z][A-Z0-9_]{2,})\}",
        r"\$([A-Z][A-Z0-9_]{2,})\b",
        r"\bexport\s+([A-Z][A-Z0-9_]{2,})\b",
    ]
    found: set[str] = set()
    for pattern in patterns:
        for match in re.findall(pattern, text):
            key = str(match).strip().upper()
            if key and key not in _ENV_IGNORE:
                found.add(key)
    return found


def detect_required_env_vars(
    tool: dict[str, Any],
    command: list[str],
    *,
    tool_env_cache: dict[str, list[str]],
) -> list[str]:
    tool_dir = Path(str(tool.get("local_path") or ""))
    cache_key = f"{tool_dir.resolve()}::{json.dumps(command, ensure_ascii=False)}"
    cached = tool_env_cache.get(cache_key)
    if cached is not None:
        return cached

    texts: list[str] = []
    script_path = resolve_tool_script_path(tool_dir, command)
    if script_path is not None:
        try:
            texts.append(script_path.read_text(encoding="utf-8", errors="ignore"))
        except OSError:
            pass
    skill_md = tool_dir / "SKILL.md"
    if skill_md.exists() and skill_md.is_file():
        try:
            texts.append(skill_md.read_text(encoding="utf-8", errors="ignore"))
        except OSError:
            pass

    required: set[str] = set()
    for text in texts:
        required.update(extract_env_vars_from_text(text))

    filtered = sorted(
        key
        for key in required
        if any(token in key for token in ("KEY", "TOKEN", "SECRET", "PASSWORD"))
    )
    tool_env_cache[cache_key] = filtered
    return filtered


def missing_required_env_vars(
    tool: dict[str, Any],
    command: list[str],
    *,
    env_map: dict[str, str],
) -> list[str]:
    required = detect_required_env_vars(tool, command, tool_env_cache={})
    missing: list[str] = []
    for key in required:
        value = env_map.get(key, "")
        if not str(value).strip():
            missing.append(key)
    return missing


# ---------------------------------------------------------------------------
# Group F — Shell deps detection & auto-provisioning
# ---------------------------------------------------------------------------

def can_auto_provision_shell_dependency(dep: str) -> bool:
    return dep in {"jq", "base64"}


def download_file(url: str, target: Path) -> str | None:
    try:
        with urlopen(url, timeout=30) as response:  # nosec B310
            data = response.read()
    except Exception as error:  # noqa: BLE001
        return str(error)

    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        if os.name != "nt":
            target.chmod(0o755)
    except OSError as error:
        return str(error)
    return None


def ensure_jq_binary(runtime_env: dict[str, str], runtime_root: Path) -> tuple[bool, str | None]:
    existing = shutil.which("jq", path=runtime_env.get("PATH", ""))
    if existing:
        return True, None

    bin_dir = runtime_root / "bin"
    if os.name == "nt":
        target = bin_dir / "jq.exe"
        if target.exists():
            return True, None
        url = "https://github.com/jqlang/jq/releases/download/jq-1.7.1/jq-windows-amd64.exe"
        error = download_file(url, target)
        return (error is None), error

    machine = platform.machine().lower()
    system = platform.system().lower()
    if system == "linux":
        suffix = "jq-linux-arm64" if "aarch64" in machine or "arm64" in machine else "jq-linux-amd64"
    elif system == "darwin":
        suffix = "jq-macos-arm64" if "arm64" in machine else "jq-macos-amd64"
    else:
        return False, f"unsupported platform for auto jq provisioning: {system}"

    target = bin_dir / "jq"
    if target.exists():
        return True, None
    url = f"https://github.com/jqlang/jq/releases/download/jq-1.7.1/{suffix}"
    error = download_file(url, target)
    return (error is None), error


def ensure_base64_utility(runtime_env: dict[str, str], runtime_root: Path) -> tuple[bool, str | None]:
    existing = shutil.which("base64", path=runtime_env.get("PATH", ""))
    if existing:
        return True, None

    if os.name != "nt":
        return False, "base64 not found and auto-provision is only implemented for Windows."

    bin_dir = runtime_root / "bin"
    py_path = bin_dir / "base64_shim.py"
    cmd_path = bin_dir / "base64.cmd"
    try:
        bin_dir.mkdir(parents=True, exist_ok=True)
        if not py_path.exists():
            py_path.write_text(
                (
                    "import base64\n"
                    "import sys\n\n"
                    "args = [a.strip() for a in sys.argv[1:]]\n"
                    "decode = ('-d' in args) or ('--decode' in args)\n"
                    "data = sys.stdin.buffer.read()\n"
                    "if decode:\n"
                    "    try:\n"
                    "        out = base64.b64decode(data, validate=False)\n"
                    "    except Exception:\n"
                    "        sys.stderr.write('base64: decode failed\\n')\n"
                    "        sys.exit(1)\n"
                    "    sys.stdout.buffer.write(out)\n"
                    "else:\n"
                    "    out = base64.b64encode(data)\n"
                    "    sys.stdout.buffer.write(out + b'\\n')\n"
                ),
                encoding="utf-8",
            )
        if not cmd_path.exists():
            python_exec = str(Path(sys.executable).resolve())
            cmd_path.write_text(
                "@echo off\r\n"
                f"\"{python_exec}\" \"%~dp0base64_shim.py\" %*\r\n",
                encoding="utf-8",
            )
    except OSError as error:
        return False, str(error)

    if shutil.which("base64", path=runtime_env.get("PATH", "")):
        return True, None
    return True, None


def extract_shell_dependencies(script_text: str) -> list[str]:
    candidates = (
        "jq",
        "curl",
        "npx",
        "node",
        "python",
        "python3",
        "git",
        "wget",
        "sed",
        "awk",
        "base64",
    )
    found: list[str] = []
    for token in candidates:
        if re.search(rf"\b{re.escape(token)}\b", script_text):
            found.append(token)
    return found


def detect_shell_dependencies(
    tool: dict[str, Any],
    command: list[str],
    *,
    shell_deps_cache: dict[str, list[str]],
) -> list[str]:
    if not command:
        return []
    first_base = Path(str(command[0]).lower()).name
    if first_base not in {"bash", "bash.exe", "sh", "sh.exe"}:
        return []

    tool_dir = Path(str(tool.get("local_path") or ""))
    script_path = resolve_tool_script_path(tool_dir, command)
    if script_path is None:
        return []

    cache_key = str(script_path.resolve())
    deps = shell_deps_cache.get(cache_key)
    if deps is None:
        try:
            script_text = script_path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            script_text = ""
        deps = extract_shell_dependencies(script_text)
        shell_deps_cache[cache_key] = deps
    return sorted(set(deps))


def missing_shell_dependencies(
    tool: dict[str, Any],
    command: list[str],
    *,
    env_map: dict[str, str],
) -> list[str]:
    deps = detect_shell_dependencies(tool, command, shell_deps_cache={})
    runtime_env = env_map or default_runtime_env()
    missing: list[str] = []
    for dep in deps:
        try:
            probe = subprocess.run(
                [command[0], "-lc", f"command -v {shlex.quote(dep)} >/dev/null 2>&1"],
                capture_output=True,
                text=True,
                timeout=4,
                env=runtime_env,
            )
        except Exception:  # noqa: BLE001
            missing.append(dep)
            continue
        if probe.returncode != 0:
            missing.append(dep)
    return sorted(set(missing))


def auto_provision_shell_dependencies(
    missing_deps: list[str],
    *,
    runtime_env: dict[str, str],
    runtime_root: Path,
) -> tuple[list[str], list[str], list[str]]:
    if not missing_deps:
        return [], [], []

    provisioned: list[str] = []
    errors: list[str] = []
    for dep in sorted(set(missing_deps)):
        if dep == "jq":
            ok, error = ensure_jq_binary(runtime_env, runtime_root)
            if ok:
                provisioned.append(dep)
            elif error:
                errors.append(f"{dep}: {error}")
        elif dep == "base64":
            ok, error = ensure_base64_utility(runtime_env, runtime_root)
            if ok:
                provisioned.append(dep)
            elif error:
                errors.append(f"{dep}: {error}")

    remaining = [dep for dep in missing_deps if dep not in provisioned]
    return remaining, provisioned, errors


# ---------------------------------------------------------------------------
# Group G — Command construction
# ---------------------------------------------------------------------------

def build_argv_command(
    *,
    command: list[str],
    args: dict[str, Any],
    tool: dict[str, Any],
) -> list[str]:
    built = list(command)

    content = str(
        args.get("content")
        or args.get("text")
        or args.get("input")
        or args.get("query")
        or ""
    ).strip()
    if content:
        built.append(content)

    title = str(args.get("title") or "").strip()
    if title:
        built.extend(["--title", title])

    output_dir = str(args.get("output_dir") or "").strip() or str(tool.get("default_output_dir") or "").strip()
    if output_dir:
        built.extend(["--output", output_dir])

    cards = args.get("cards")
    if isinstance(cards, int) and cards > 0:
        built.extend(["--cards", str(cards)])

    single = args.get("single")
    if isinstance(single, bool) and single:
        built.append("--single")

    with_images = args.get("with_images")
    if isinstance(with_images, bool) and with_images:
        built.append("--with-images")

    return built


def build_argv_json_command(
    *,
    command: list[str],
    args: dict[str, Any],
) -> list[str]:
    payload = dict(args)
    if "query" not in payload:
        content = str(payload.get("content") or payload.get("text") or "").strip()
        if content:
            payload["query"] = content
    payload.pop("content", None)
    payload.pop("text", None)
    if "query" not in payload:
        payload["query"] = ""
    # Keep argv JSON ASCII-safe so shell runtimes on Windows do not corrupt
    # non-ASCII bytes when forwarding arguments to external tools.
    json_arg = json.dumps(payload, ensure_ascii=True)
    return [*command, json_arg]


# ---------------------------------------------------------------------------
# Group H — Skill preflight & tool list
# ---------------------------------------------------------------------------

def get_executable_skills(skills: list[Any]) -> list[dict[str, Any]]:
    executable: list[dict[str, Any]] = []
    for skill in skills:
        tool = getattr(skill, "tool", None)
        local_path = getattr(skill, "local_path", None)
        if not isinstance(tool, dict):
            continue
        command = tool.get("command")
        if not isinstance(command, list) or not command:
            continue
        if not isinstance(local_path, str) or not local_path:
            continue
        local_dir = Path(local_path)
        if not local_dir.exists() or not local_dir.is_dir():
            continue

        input_schema = tool.get("input_schema")
        if not isinstance(input_schema, dict):
            input_schema = {"type": "object", "properties": {}}

        normalized_command = [str(part).strip() for part in command if str(part).strip()]
        if not normalized_command:
            continue
        if not is_command_runnable(local_dir, normalized_command):
            continue

        tool_name = str(tool.get("name") or skill.id).strip()
        if not tool_name:
            continue
        base_name = re.sub(r"[^a-zA-Z0-9_]", "_", tool_name)[:40] or "tool"
        safe_name = f"{skill.id[:16]}_{base_name}"

        executable.append(
            {
                "tool_kind": "skill",
                "skill_id": skill.id,
                "skill_name": skill.name,
                "local_path": str(local_dir),
                "name": safe_name,
                "description": str(tool.get("description") or skill.description or "").strip(),
                "input_schema": input_schema,
                "command": normalized_command,
                "timeout_seconds": int(tool.get("timeout_seconds") or 20),
                "input_mode": str(tool.get("input_mode") or "stdin_json").strip() or "stdin_json",
                "default_output_dir": str(tool.get("default_output_dir") or "").strip(),
            }
        )
    return executable


# ---------------------------------------------------------------------------
# Group I — The big one: execute_local_skill_tool
# ---------------------------------------------------------------------------

def execute_local_skill_tool(
    function_name: str,
    args: dict[str, Any],
    tool_registry: dict[str, dict[str, Any]],
    *,
    prepared_node_dirs: set[str],
    prepared_python_dirs: set[str],
    runtime_root: Path,
    _execute_mcp_tool: Any = None,
) -> tuple[str, dict[str, Any], set[str], set[str]]:
    """Execute a local skill tool.

    Returns (result_text, tool_meta, prepared_node_dirs, prepared_python_dirs).
    The prepared_*_dirs sets are updated and returned.
    _execute_mcp_tool is a callback for MCP tool execution (provided by the gateway).
    """
    tool = tool_registry.get(function_name)
    if not tool:
        message = f"Tool '{function_name}' is not registered."
        return message, {
            "ok": False,
            "error": message,
            "generated_files": [],
            "output_dir": None,
            "skill_id": None,
            "skill_name": None,
        }, prepared_node_dirs, prepared_python_dirs

    if str(tool.get("tool_kind") or "").strip() == "builtin":
        result, meta = tool_builtin.execute_builtin_tool(function_name, args, tool)
        return result, meta, prepared_node_dirs, prepared_python_dirs

    if str(tool.get("tool_kind") or "").strip() == "mcp":
        if _execute_mcp_tool is not None:
            result, meta = _execute_mcp_tool(function_name, args, tool)
            return result, meta, prepared_node_dirs, prepared_python_dirs
        message = f"Tool '{function_name}' requires MCP execution but no MCP handler is available."
        return message, {
            "ok": False,
            "error": message,
            "generated_files": [],
            "output_dir": None,
            "skill_id": tool.get("skill_id"),
            "skill_name": tool.get("skill_name"),
        }, prepared_node_dirs, prepared_python_dirs

    if str(tool.get("execution_mode") or "").strip() == "builtin_fs":
        result, meta = tool_builtin.execute_builtin_filesystem_tool(function_name, args, tool)
        return result, meta, prepared_node_dirs, prepared_python_dirs

    cwd = tool["local_path"]
    command = list(tool["command"])
    command = resolve_runtime_command(command)
    timeout_seconds = max(1, int(tool["timeout_seconds"]))
    input_mode = str(tool.get("input_mode") or "stdin_json").strip() or "stdin_json"
    output_dir = str(args.get("output_dir") or "").strip() or str(tool.get("default_output_dir") or "").strip()
    tool_meta: dict[str, Any] = {
        "ok": False,
        "error": None,
        "generated_files": [],
        "output_dir": output_dir or None,
        "skill_id": tool.get("skill_id"),
        "skill_name": tool.get("skill_name"),
        "required_env_vars": [],
        "missing_env_vars": [],
        "required_shell_dependencies": [],
        "missing_shell_dependencies": [],
        "auto_provisioned_shell_dependencies": [],
        "auto_provision_errors": [],
        "missing_launchers": [],
        "attempt_count": 0,
        "max_attempts": 1,
        "retry_events": [],
    }

    if not command:
        message = f"Tool '{function_name}' has no command."
        tool_meta["error"] = message
        return message, tool_meta, prepared_node_dirs, prepared_python_dirs
    tool_dir = Path(cwd)
    if not tool_dir.exists() or not tool_dir.is_dir():
        message = f"Tool '{function_name}' path is invalid: {cwd}"
        tool_meta["error"] = message
        return message, tool_meta, prepared_node_dirs, prepared_python_dirs
    if not is_command_runnable(tool_dir, command):
        message = f"Tool '{function_name}' command target is missing."
        tool_meta["error"] = message
        return message, tool_meta, prepared_node_dirs, prepared_python_dirs

    runtime_env = build_runtime_env(tool_dir=tool_dir, runtime_root=runtime_root)
    missing_launchers_list = missing_command_launchers(command)
    tool_meta["missing_launchers"] = missing_launchers_list
    if missing_launchers_list:
        message = missing_launcher_message(missing_launchers_list)
        tool_meta["error"] = message
        return message, tool_meta, prepared_node_dirs, prepared_python_dirs

    # Re-use caches local to this function call (they're dicts we can pass around)
    _local_env_cache: dict[str, list[str]] = {}
    _local_deps_cache: dict[str, list[str]] = {}

    required_deps = detect_shell_dependencies(tool, command, shell_deps_cache=_local_deps_cache)
    tool_meta["required_shell_dependencies"] = required_deps
    missing_deps = missing_shell_dependencies(tool, command, env_map=runtime_env)
    if missing_deps:
        missing_deps, auto_provisioned, auto_provision_errors = auto_provision_shell_dependencies(
            missing_deps,
            runtime_env=runtime_env,
            runtime_root=runtime_root,
        )
        tool_meta["auto_provisioned_shell_dependencies"] = auto_provisioned
        tool_meta["auto_provision_errors"] = auto_provision_errors
    tool_meta["missing_shell_dependencies"] = missing_deps
    if missing_deps:
        joined = ", ".join(missing_deps)
        message = (
            f"Tool '{function_name}' missing required shell dependencies: {joined}. "
            "Please install them in the runtime environment. "
            "On Unix you can run backend/scripts/bootstrap-runtime.sh."
        )
        tool_meta["error"] = message
        return message, tool_meta, prepared_node_dirs, prepared_python_dirs

    required_env = detect_required_env_vars(tool, command, tool_env_cache=_local_env_cache)
    tool_meta["required_env_vars"] = required_env
    missing_env = missing_required_env_vars(tool, command, env_map=runtime_env)
    tool_meta["missing_env_vars"] = missing_env
    if missing_env:
        joined = ", ".join(missing_env)
        message = (
            f"Tool '{function_name}' requires environment variables: {joined}. "
            "Please configure them in backend runtime environment."
        )
        tool_meta["error"] = message
        return message, tool_meta, prepared_node_dirs, prepared_python_dirs

    first = command[0]
    first_lower = first.lower()
    first_base = Path(first_lower).name
    if is_node_launcher(first):
        cache_key_node = str(tool_dir.resolve())
        if cache_key_node not in prepared_node_dirs:
            prepare_error = prepare_node_runtime(tool_dir, runtime_env=runtime_env)
            if prepare_error:
                message = f"Tool '{function_name}' runtime preparation failed: {prepare_error}"
                tool_meta["error"] = prepare_error
                return message, tool_meta, prepared_node_dirs, prepared_python_dirs
            prepared_node_dirs.add(cache_key_node)

    python_exec = sys.executable
    if first_lower.endswith(".py") or is_python_launcher(first):
        prepared_python, prepare_error, prepared_python_dirs = prepare_python_runtime(
            tool_dir=tool_dir,
            runtime_env=runtime_env,
            prepared_python_dirs=prepared_python_dirs,
            runtime_root=runtime_root,
        )
        if prepare_error:
            message = f"Tool '{function_name}' runtime preparation failed: {prepare_error}"
            tool_meta["error"] = prepare_error
            return message, tool_meta, prepared_node_dirs, prepared_python_dirs
        if prepared_python:
            python_exec = prepared_python
            venv_bin = str(Path(python_exec).parent)
            current_path = str(runtime_env.get("PATH") or "")
            if venv_bin and venv_bin not in current_path:
                runtime_env["PATH"] = (
                    f"{venv_bin}{os.pathsep}{current_path}" if current_path else venv_bin
                )
    if first_lower.endswith(".py"):
        command = [python_exec, command[0], *command[1:]]
    elif is_python_launcher(first):
        command[0] = python_exec

    stdin_data: str | None = None
    argv_json_payload: str | None = None
    if input_mode == "argv_content":
        command = build_argv_command(command=command, args=args, tool=tool)
    elif input_mode == "argv_json":
        command = build_argv_json_command(command=command, args=args)
        if command:
            argv_json_payload = str(command[-1])
    else:
        stdin_data = json.dumps(args, ensure_ascii=False)

    inlined_script: str | None = None
    if first_base in {"bash", "bash.exe", "sh", "sh.exe"}:
        if input_mode == "argv_json" and argv_json_payload is not None:
            runtime_env["SKILL_JSON_INPUT_B64"] = base64.b64encode(
                argv_json_payload.encode("utf-8")
            ).decode("ascii")
            # For shell JSON mode, pass payload through base64 env and inject as $1
            # to avoid platform-specific argv quoting/encoding issues.
            command = command[:-1]
        command, inlined_script = inline_shell_script(tool_dir, command)
        if inlined_script is not None and stdin_data is None:
            if input_mode == "argv_json" and argv_json_payload is not None:
                inlined_script = (
                    "if [ -n \"${SKILL_JSON_INPUT_B64:-}\" ]; then\n"
                    "  _skill_json_input=\"$(printf '%s' \"$SKILL_JSON_INPUT_B64\" | base64 -d 2>/dev/null || printf '%s' \"$SKILL_JSON_INPUT_B64\" | base64 --decode 2>/dev/null)\"\n"
                    "  set -- \"$_skill_json_input\" \"$@\"\n"
                    "fi\n\n"
                    + inlined_script
                )
            export_lines: list[str] = []
            for key in required_env:
                value = runtime_env.get(key, "")
                if not str(value).strip():
                    continue
                export_lines.append(f"export {key}={shlex.quote(str(value))}")
            if export_lines:
                inlined_script = "\n".join([*export_lines, "", inlined_script])
            stdin_data = inlined_script

    run_text_mode = True
    run_input: str | bytes | None = stdin_data
    if inlined_script is not None and stdin_data is not None:
        run_text_mode = False
        run_input = stdin_data.encode("utf-8")

    retry_limit = tool_retry.tool_retry_limit(tool=tool)
    max_attempts = max(1, 1 + retry_limit)
    backoff_base_seconds = tool_retry.tool_retry_backoff_seconds()
    tool_meta["max_attempts"] = max_attempts
    retry_events: list[dict[str, Any]] = []
    stdout = ""
    stderr = ""
    last_error_text: str | None = None

    for attempt in range(1, max_attempts + 1):
        tool_meta["attempt_count"] = attempt
        try:
            completed = subprocess.run(
                command,
                input=run_input,
                capture_output=True,
                text=run_text_mode,
                cwd=str(tool_dir),
                timeout=timeout_seconds,
                env=runtime_env,
            )
        except subprocess.TimeoutExpired:
            error_text = f"Tool '{function_name}' timed out after {timeout_seconds}s."
            last_error_text = error_text
            if attempt < max_attempts and tool_retry.is_transient_tool_error(error_text):
                delay_ms = int(backoff_base_seconds * (2 ** (attempt - 1)) * 1000)
                retry_events.append(
                    {
                        "attempt": attempt,
                        "max_attempts": max_attempts,
                        "delay_ms": delay_ms,
                        "reason": error_text[:300],
                    }
                )
                time.sleep(delay_ms / 1000)
                continue
            tool_meta["error"] = error_text
            tool_meta["retry_events"] = retry_events
            return error_text, tool_meta, prepared_node_dirs, prepared_python_dirs
        except Exception as error:  # noqa: BLE001
            error_text = str(error).strip() or f"Tool '{function_name}' execution failed."
            last_error_text = error_text
            if attempt < max_attempts and tool_retry.is_transient_tool_error(error_text):
                delay_ms = int(backoff_base_seconds * (2 ** (attempt - 1)) * 1000)
                retry_events.append(
                    {
                        "attempt": attempt,
                        "max_attempts": max_attempts,
                        "delay_ms": delay_ms,
                        "reason": error_text[:300],
                    }
                )
                time.sleep(delay_ms / 1000)
                continue
            tool_meta["error"] = error_text[:1200]
            tool_meta["retry_events"] = retry_events
            return f"Tool '{function_name}' execution failed: {error_text[:1200]}", tool_meta, prepared_node_dirs, prepared_python_dirs

        if run_text_mode:
            stdout = (completed.stdout or "").strip()
            stderr = (completed.stderr or "").strip()
        else:
            stdout = bytes(completed.stdout or b"").decode("utf-8", errors="replace").strip()
            stderr = bytes(completed.stderr or b"").decode("utf-8", errors="replace").strip()

        if completed.returncode != 0:
            error_text = (stderr or stdout or f"exit code {completed.returncode}").strip()
            last_error_text = error_text
            if attempt < max_attempts and tool_retry.is_transient_tool_error(error_text):
                delay_ms = int(backoff_base_seconds * (2 ** (attempt - 1)) * 1000)
                retry_events.append(
                    {
                        "attempt": attempt,
                        "max_attempts": max_attempts,
                        "delay_ms": delay_ms,
                        "reason": error_text[:300],
                    }
                )
                time.sleep(delay_ms / 1000)
                continue
            tool_meta["error"] = error_text[:1200]
            tool_meta["retry_events"] = retry_events
            return f"Tool '{function_name}' failed: {error_text[:1200]}", tool_meta, prepared_node_dirs, prepared_python_dirs

        structured_error = tool_retry.extract_structured_tool_error(stdout) or tool_retry.extract_structured_tool_error(stderr)
        if structured_error:
            last_error_text = structured_error
            if attempt < max_attempts and tool_retry.is_transient_tool_error(structured_error):
                delay_ms = int(backoff_base_seconds * (2 ** (attempt - 1)) * 1000)
                retry_events.append(
                    {
                        "attempt": attempt,
                        "max_attempts": max_attempts,
                        "delay_ms": delay_ms,
                        "reason": structured_error[:300],
                    }
                )
                time.sleep(delay_ms / 1000)
                continue
            tool_meta["error"] = structured_error[:1200]
            tool_meta["retry_events"] = retry_events
            return f"Tool '{function_name}' failed: {structured_error[:1200]}", tool_meta, prepared_node_dirs, prepared_python_dirs
        break
    else:
        fallback_error = (last_error_text or f"Tool '{function_name}' failed.").strip()
        tool_meta["error"] = fallback_error[:1200]
        tool_meta["retry_events"] = retry_events
        return f"Tool '{function_name}' failed: {fallback_error[:1200]}", tool_meta, prepared_node_dirs, prepared_python_dirs

    generated_files: list[str] = []
    if output_dir:
        output_path = Path(output_dir)
        if not output_path.is_absolute():
            output_path = tool_dir / output_path
        if output_path.exists() and output_path.is_dir():
            for file_path in sorted(output_path.rglob("*")):
                if not file_path.is_file():
                    continue
                try:
                    relative = file_path.relative_to(output_path).as_posix()
                except ValueError:
                    relative = file_path.name
                generated_files.append(relative)
                if len(generated_files) >= 12:
                    break
    tool_meta["retry_events"] = retry_events
    tool_meta["generated_files"] = generated_files
    tool_meta["ok"] = True

    if stdout:
        result_text = stdout[:1200]
        if generated_files:
            listing = "\n".join(f"- {name}" for name in generated_files)
            return f"{result_text}\n\nGenerated files in {output_dir}:\n{listing}", tool_meta, prepared_node_dirs, prepared_python_dirs
        return result_text, tool_meta, prepared_node_dirs, prepared_python_dirs
    if stderr:
        return stderr[:1200], tool_meta, prepared_node_dirs, prepared_python_dirs
    if generated_files:
        listing = "\n".join(f"- {name}" for name in generated_files)
        return f"Tool '{function_name}' completed.\nGenerated files in {output_dir}:\n{listing}", tool_meta, prepared_node_dirs, prepared_python_dirs
    return f"Tool '{function_name}' completed.", tool_meta, prepared_node_dirs, prepared_python_dirs


# ---------------------------------------------------------------------------
# Group J — Skill preflight (public method)
# ---------------------------------------------------------------------------

def build_skill_preflight(
    skill: Any,
    *,
    runtime_root: Path,
    bundled_runtime_root: Path | None,
    tool_env_cache: dict[str, list[str]],
    shell_deps_cache: dict[str, list[str]],
) -> dict[str, Any]:
    # Ensure the bundled runtime root is available to the bundled_* functions
    set_bundled_runtime_root(bundled_runtime_root)

    skill_id = str(getattr(skill, "id", "") or "").strip()
    skill_name = str(getattr(skill, "name", "") or "").strip()
    local_path = str(getattr(skill, "local_path", "") or "").strip()
    tool = getattr(skill, "tool", None)

    base: dict[str, Any] = {
        "skill_id": skill_id,
        "skill_name": skill_name,
        "tool_enabled": False,
        "ready": True,
        "status": "prompt_only",
        "command": [],
        "input_mode": None,
        "timeout_seconds": None,
        "required_env_vars": [],
        "missing_env_vars": [],
        "required_shell_dependencies": [],
        "missing_shell_dependencies": [],
        "auto_provisioned_shell_dependencies": [],
        "auto_provision_errors": [],
        "missing_launchers": [],
        "node_prepare_required": False,
        "python_prepare_required": False,
        "message": "Prompt-only skill (no executable tool).",
    }
    if not isinstance(tool, dict):
        return base

    base["tool_enabled"] = True
    command = [str(part).strip() for part in (tool.get("command") or []) if str(part).strip()]
    command = resolve_runtime_command(command)
    base["command"] = command
    base["input_mode"] = str(tool.get("input_mode") or "stdin_json").strip() or "stdin_json"
    base["timeout_seconds"] = int(tool.get("timeout_seconds") or 20)

    if not command:
        base.update(
            {
                "ready": False,
                "status": "invalid_tool",
                "message": "Tool command is missing.",
            }
        )
        return base

    if not local_path:
        base.update(
            {
                "ready": False,
                "status": "invalid_local_path",
                "message": "Skill local path is missing.",
            }
        )
        return base

    tool_dir = Path(local_path)
    if not tool_dir.exists() or not tool_dir.is_dir():
        base.update(
            {
                "ready": False,
                "status": "invalid_local_path",
                "message": f"Skill local path does not exist: {local_path}",
            }
        )
        return base

    missing_launchers_list = missing_command_launchers(command)
    if missing_launchers_list:
        base.update(
            {
                "ready": False,
                "status": "missing_launcher",
                "missing_launchers": missing_launchers_list,
                "message": missing_launcher_message(missing_launchers_list),
            }
        )
        return base

    if not is_command_runnable(tool_dir, command):
        base.update(
            {
                "ready": False,
                "status": "missing_command_target",
                "message": "Tool script or command target is missing.",
            }
        )
        return base

    tool_ctx = {"local_path": str(tool_dir)}
    runtime_env = build_runtime_env(tool_dir=tool_dir, runtime_root=runtime_root)
    required_env_vars = detect_required_env_vars(tool_ctx, command, tool_env_cache=tool_env_cache)
    missing_env_vars = [key for key in required_env_vars if not str(runtime_env.get(key, "")).strip()]
    required_shell_deps = detect_shell_dependencies(tool_ctx, command, shell_deps_cache=shell_deps_cache)
    missing_shell_deps = missing_shell_dependencies(tool_ctx, command, env_map=runtime_env)
    if missing_shell_deps:
        missing_shell_deps, auto_provisioned, auto_provision_errors = auto_provision_shell_dependencies(
            missing_shell_deps,
            runtime_env=runtime_env,
            runtime_root=runtime_root,
        )
    else:
        auto_provisioned = []
        auto_provision_errors = []

    base["required_env_vars"] = required_env_vars
    base["missing_env_vars"] = missing_env_vars
    base["required_shell_dependencies"] = required_shell_deps
    base["missing_shell_dependencies"] = missing_shell_deps
    base["auto_provisioned_shell_dependencies"] = auto_provisioned
    base["auto_provision_errors"] = auto_provision_errors

    first = command[0]
    if is_node_launcher(first):
        package_json = tool_dir / "package.json"
        node_modules = tool_dir / "node_modules"
        node_prepare_required = package_json.exists() and not node_modules.exists()
        base["node_prepare_required"] = node_prepare_required
    if first.lower().endswith(".py") or is_python_launcher(first):
        requirements = tool_dir / "requirements.txt"
        base["python_prepare_required"] = requirements.exists() and requirements.is_file()

    if missing_shell_deps:
        joined = ", ".join(missing_shell_deps)
        base.update(
            {
                "ready": False,
                "status": "missing_shell_dependencies",
                "message": (
                    f"Missing shell dependencies: {joined}. "
                    "Install them manually (e.g., jq), or run backend/scripts/bootstrap-runtime.sh on Unix."
                ),
            }
        )
        return base

    if missing_env_vars:
        joined = ", ".join(missing_env_vars)
        base.update(
            {
                "ready": False,
                "status": "missing_environment",
                "message": f"Missing environment variables: {joined}",
            }
        )
        return base

    base.update(
        {
            "ready": True,
            "status": "ready",
            "message": (
                "Tool is ready."
                if not (base["node_prepare_required"] or base["python_prepare_required"])
                else (
                    "Tool is ready (runtime dependencies may install on first execution)."
                )
            ),
        }
    )
    if auto_provisioned:
        base["message"] = (
            f"Tool is ready. Auto-provisioned shell dependencies: {', '.join(auto_provisioned)}."
        )
    return base
