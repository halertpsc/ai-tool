import os
import sys
from pathlib import Path
from typing import Any, Dict, Optional

try:
    import tomllib
except ImportError:
    import tomli as tomllib  # type: ignore[no-redef]

VALID_KEYS = {
    "url",
    "model",
    "api-key",
    "max-tokens",
    "temperature",
    "referer",
    "title",
    "tools",
    "tools-root",
    "system-prompt",
    "vision",
}

# CLI-facing key (hyphen) → TOML file key (underscore)
KEY_MAP = {
    "url": "url",
    "model": "model",
    "api-key": "api_key",
    "max-tokens": "max_tokens",
    "temperature": "temperature",
    "referer": "referer",
    "title": "title",
    "tools": "tools",
    "tools-root": "tools_root",
    "system-prompt": "system_prompt",
    "vision": "vision",
}

KEY_TYPES: Dict[str, type] = {
    "url": str,
    "model": str,
    "api-key": str,
    "max-tokens": int,
    "temperature": float,
    "referer": str,
    "title": str,
    "tools": bool,
    "tools-root": str,
    "system-prompt": str,
    "vision": str,
}

ENV_MAP = {
    "url": "VLLM_URL",
    "model": "VLLM_MODEL",
    "api-key": "VLLM_API_KEY",
    "referer": "VLLM_REFERER",
    "title": "VLLM_TITLE",
    "tools": "VLLM_TOOLS",
    "tools-root": "VLLM_TOOLS_ROOT",
    "system-prompt": "VLLM_SYSTEM_PROMPT",
    "vision": "VLLM_VISION",
}

VISION_VALUES = ("auto", "true", "false")

_REVERSE_KEY_MAP = {v: k for k, v in KEY_MAP.items()}


def get_config_path() -> Path:
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", Path.home()))
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return base / "vllm-cli" / "config.toml"


def config_read() -> Dict[str, Any]:
    path = get_config_path()
    if not path.exists():
        return {}
    with open(path, "rb") as f:
        data = tomllib.load(f)
    # Normalize underscore TOML keys back to CLI hyphen keys
    return {_REVERSE_KEY_MAP.get(k, k): v for k, v in data.items()}


def _format_toml_value(v: Any) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, str):
        escaped = v.replace("\\", "\\\\").replace('"', '\\"')
        return f'"{escaped}"'
    return str(v)


def config_write(updates: Dict[str, Any]) -> None:
    path = get_config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    current = config_read()
    current.update(updates)
    lines = [
        f"{KEY_MAP.get(k, k)} = {_format_toml_value(v)}"
        for k, v in current.items()
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def resolve_settings(cli_overrides: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Merge config sources with priority: CLI flags > env vars > config file."""
    settings = config_read()
    for key, env_var in ENV_MAP.items():
        val = os.environ.get(env_var)
        if val is not None:
            settings[key] = val
    for key, val in (cli_overrides or {}).items():
        if val is not None:
            settings[key] = val
    return settings


def coerce_bool(value: Any) -> bool:
    """Normalize a bool-ish setting value (TOML bool, env/CLI string, or bool) to bool."""
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    if isinstance(value, str):
        return value.strip().lower() in ("1", "true", "yes", "on")
    return bool(value)


def normalize_vision(value: Any) -> str:
    """Normalize a vision setting (string in any case, TOML bool, or None when unset)
    to "auto", "true" or "false". Raises ValueError for anything else."""
    if value is None:
        return "auto"
    normalized = str(value).strip().lower()
    if normalized not in VISION_VALUES:
        raise ValueError(
            f"Invalid value for 'vision': '{value}'. Accepted values: {', '.join(VISION_VALUES)}"
        )
    return normalized


def load_system_prompt(path: Optional[str]) -> Optional[str]:
    """Read the system prompt file. Returns None if the path is empty or the file is
    blank; exits with an error if the file cannot be used."""
    if not path:
        return None
    expanded = os.path.expanduser(str(path))
    try:
        # Read bytes so line endings are kept; utf-8-sig drops an optional BOM.
        text = Path(expanded).read_bytes().decode("utf-8-sig")
    except (OSError, ValueError) as exc:
        if isinstance(exc, UnicodeDecodeError):
            reason = "not valid UTF-8"
        else:
            reason = getattr(exc, "strerror", None) or str(exc)
        raise SystemExit(
            f"Error: cannot read system prompt file '{expanded}': {reason}. "
            "The system prompt must be given as a path to a UTF-8 text file."
        )
    return text if text.strip() else None


def require_url(settings: Dict[str, Any]) -> str:
    url = settings.get("url")
    if not url:
        raise SystemExit(
            "Error: server URL is not configured. "
            "Run `vllm-cli config set url <URL>` or use --url"
        )
    return url
