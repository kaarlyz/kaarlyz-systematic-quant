"""
Config Module: Pola N Baku Live Paper Engine
Konfigurasi profil broker, spesifikasi instrumen, dan path MT5 Data Bridge.
"""

import getpass
import os
import platform
from pathlib import Path


def resolve_mt5_common_files() -> Path:
    """Resolve MetaTrader 5 Common/Files path cross-platform (Linux Wine / Windows)."""
    env_dir = os.environ.get("MT5_COMMON_FILES")
    if env_dir:
        return Path(env_dir).expanduser()

    if platform.system() == "Windows":
        appdata = Path(os.environ.get("APPDATA", Path.home() / "AppData/Roaming"))
        return appdata / "MetaQuotes/Terminal/Common/Files"

    user = getpass.getuser()
    wine_prefix = Path(os.environ.get("WINEPREFIX", Path.home() / ".wine-mt5")).expanduser()
    candidates = [
        wine_prefix / f"drive_c/users/{user}/AppData/Roaming/MetaQuotes/Terminal/Common/Files",
        Path.home() / f".wine/drive_c/users/{user}/AppData/Roaming/MetaQuotes/Terminal/Common/Files",
    ]
    for path in candidates:
        if path.exists():
            return path
    return candidates[0]


WINE_COMMON_FILES = resolve_mt5_common_files()

# Workspace directories (portable across machines/OS)
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
REPORTS_DIR = PROJECT_ROOT / "reports"
SRC_DIR = PROJECT_ROOT / "src"

# Buat direktori jika belum ada
DATA_DIR.mkdir(parents=True, exist_ok=True)
REPORTS_DIR.mkdir(parents=True, exist_ok=True)

# Nama file CSV yang ditulis oleh PolaN_DataBridge.mq5
BRIDGE_CANDLE_FILE = "polan_bridge.csv"
BRIDGE_TICK_FILE = "polan_tick.csv"
BRIDGE_ACCOUNT_FILE = "polan_account.csv"

# Spesifikasi Kalibrasi Pola N Baku per Instrumen
INSTRUMENT_SPECS = {
    "XAUUSD": {
        "name": "Gold / XAUUSD",
        "digits": 2,
        "point": 0.01,
        "contract_size": 100,  # 1 lot = 100 oz
        "min_span": 1.0,       # $1.00 lebar kotak minimal
        "max_span": 25.0,      # $25.00 lebar kotak maksimal
        "buffer": 0.20,        # $0.20 buffer proteksi SL
        "base_slippage": 0.05, # $0.05 slippage dasar ECN
        "comm_per_lot": 7.00,  # $7.00 per standard lot round-turn ($0.07/oz)
    },
    "NAS100": {
        "name": "Nasdaq 100 / US100",
        "digits": 2,
        "point": 0.01,
        "contract_size": 1,
        "min_span": 10.0,
        "max_span": 150.0,
        "buffer": 1.00,
        "base_slippage": 0.50,
        "comm_per_lot": 2.00,
    },
    "BTCUSD": {
        "name": "Bitcoin / BTCUSD",
        "digits": 2,
        "point": 0.01,
        "contract_size": 1,
        "min_span": 30.0,
        "max_span": 500.0,
        "buffer": 5.00,
        "base_slippage": 5.00,
        "comm_per_lot": 0.00,
    },
    "EURUSD": {
        "name": "EUR/USD",
        "digits": 5,
        "point": 0.00001,
        "contract_size": 100000,
        "min_span": 0.0004,
        "max_span": 0.0050,
        "buffer": 0.00005,
        "base_slippage": 0.00002,
        "comm_per_lot": 6.00,
    },
    "GBPJPY": {
        "name": "GBP/JPY",
        "digits": 3,
        "point": 0.001,
        "contract_size": 100000,
        "min_span": 0.08,
        "max_span": 0.80,
        "buffer": 0.010,
        "base_slippage": 0.005,
        "comm_per_lot": 6.00,
    }
}

# Profil Akun Broker / Prop Firm
BROKER_PROFILES = {
    "vt_markets_cent": {
        "title": "VT Markets ECN Cent (Live 3)",
        "currency": "USC",
        "initial_balance": 1000.0,  # 1000 USC = $10.00 USD
        "risk_percent": 1.0,        # 1% per trade = 10 USC
        "default_lot": 0.01,        # 0.01 lot cent
        "is_cent_account": True,
        "leverage": 500,
        "target_rr": 1.5,
        "expired_bars": 15,
        "swing_k": 2
    },
    "the_5ers_2.5k": {
        "title": "The 5ers $2,500 High Stakes Challenge",
        "currency": "USD",
        "initial_balance": 2500.0,
        "risk_percent": 0.5,        # 0.5% = $12.50 per trade
        "default_lot": 0.02,        # dinamis dihitung dari SL
        "is_cent_account": False,
        "leverage": 100,
        "target_rr": 1.5,
        "expired_bars": 15,
        "swing_k": 2,
        "max_daily_loss": 125.0,    # 5% daily DD
        "max_total_loss": 250.0,    # 10% total DD
    },
    "ftmo_10k": {
        "title": "FTMO $10,000 Challenge",
        "currency": "USD",
        "initial_balance": 10000.0,
        "risk_percent": 1.0,        # 1.0% = $100 per trade
        "default_lot": 0.10,
        "is_cent_account": False,
        "leverage": 100,
        "target_rr": 1.5,
        "expired_bars": 15,
        "swing_k": 2,
        "max_daily_loss": 500.0,
        "max_total_loss": 1000.0,
    }
}
