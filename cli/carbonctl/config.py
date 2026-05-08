from __future__ import annotations

import os
from pathlib import Path

try:
    import tomllib
except ImportError:
    import tomli as tomllib  # type: ignore[no-redef]

_CONFIG_PATH = Path.home() / ".carbonctl" / "config.toml"

_DEFAULT_BASE_URL = "http://localhost:8000"


def _load_toml() -> dict[str, str]:
    if not _CONFIG_PATH.exists():
        return {}
    with open(_CONFIG_PATH, "rb") as f:
        data = tomllib.load(f)
    return {k: str(v) for k, v in data.get("default", {}).items()}


def resolve_api_key(flag_value: str | None = None) -> str:
    if flag_value:
        return flag_value
    env = os.environ.get("CARBONCTL_API_KEY")
    if env:
        return env
    toml = _load_toml()
    if "api_key" in toml:
        return toml["api_key"]
    raise ValueError(
        "No API key found. Set CARBONCTL_API_KEY, add api_key to ~/.carbonctl/config.toml, "
        "or pass --api-key."
    )


def resolve_base_url(flag_value: str | None = None) -> str:
    if flag_value:
        return flag_value
    env = os.environ.get("CARBONCTL_BASE_URL")
    if env:
        return env
    toml = _load_toml()
    return toml.get("base_url", _DEFAULT_BASE_URL)
