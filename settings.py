"""Rate-limit settings: read config.default.toml, then apply data/config.toml on top if it exists."""
import os
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).parent
DEFAULT = ROOT / "config.default.toml"
OVERRIDE = Path(os.environ.get("DD_CONFIG", ROOT / "data" / "config.toml"))


class ConfigError(Exception):
    pass


def _merge(base, extra, where=""):
    """Only accept keys from the defaults; values must be positive, and integers where the default is an integer."""
    out = dict(base)
    for key, value in extra.items():
        name, default = where + key, base.get(key)
        if key not in base:
            raise ConfigError(f"unknown setting: {name}")
        if isinstance(default, dict):
            if not isinstance(value, dict):
                raise ConfigError(f"{name} must be a table like {{ burst = 10, every = 60 }}")
            out[key] = _merge(default, value, name + ".")
            continue
        integer = isinstance(default, int)
        if isinstance(value, bool) or not isinstance(value, int if integer else (int, float)) or value <= 0:
            raise ConfigError(f"{name} must be a positive {'integer' if integer else 'number'}, got {value!r}")
        out[key] = value
    return out


def load():
    config = tomllib.loads(DEFAULT.read_text("utf-8"))
    if OVERRIDE.exists():
        try:
            config = _merge(config, tomllib.loads(OVERRIDE.read_text("utf-8")))
        except tomllib.TOMLDecodeError as e:
            raise ConfigError(f"{OVERRIDE}: {e}")
    return config


try:
    C = load()
except ConfigError as e:
    sys.exit(f"Config error: {e}")
