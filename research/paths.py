"""Portable path and environment helpers for KAFX Pola N research scripts."""

import getpass
import os
import platform
from pathlib import Path

RESEARCH_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = RESEARCH_DIR.parent
DATA_DIR = PROJECT_ROOT / "data"
REPORTS_DIR = PROJECT_ROOT / "reports"


def resolve_mt5_common_files() -> Path:
    """Resolve MT5 Common/Files directory via env var or platform default."""
    env_dir = os.environ.get("MT5_COMMON_FILES")
    if env_dir:
        return Path(env_dir).expanduser()
    if platform.system() == "Windows":
        return Path(os.environ.get("APPDATA", Path.home() / "AppData/Roaming")) / "MetaQuotes/Terminal/Common/Files"
    user = getpass.getuser()
    wine_prefix = Path(os.environ.get("WINEPREFIX", Path.home() / ".wine-mt5")).expanduser()
    return wine_prefix / f"drive_c/users/{user}/AppData/Roaming/MetaQuotes/Terminal/Common/Files"


def resolve_data_file(filename: str) -> str:
    """Look for a dataset inside repo data/ first, then MT5 Common/Files."""
    local = DATA_DIR / filename
    if local.exists():
        return str(local)
    mt5_csv = resolve_mt5_common_files() / filename
    return str(mt5_csv)


def resolve_mt5_port_dir() -> str:
    return str(Path(os.environ.get("MT5_PORT_DIR", PROJECT_ROOT / "mt5_port")).expanduser())


def resolve_wine_prefix() -> str:
    return str(Path(os.environ.get("WINEPREFIX", Path.home() / ".wine-mt5")).expanduser())


def get_mt5_login() -> str:
    return os.environ.get("MT5_LOGIN", "YOUR_MT5_LOGIN")


def get_mt5_server() -> str:
    return os.environ.get("MT5_SERVER", "Exness-MT5Real")
