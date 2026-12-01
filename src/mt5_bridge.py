"""
MT5 Data Bridge Reader
Membaca file CSV yang di-stream secara realtime oleh PolaN_DataBridge.ex5 dari MT5 (Wine).
"""

import os
import csv
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from config import WINE_COMMON_FILES, BRIDGE_CANDLE_FILE, BRIDGE_TICK_FILE, BRIDGE_ACCOUNT_FILE

class MT5BridgeReader:
    def __init__(self, bridge_dir: Path = WINE_COMMON_FILES):
        self.bridge_dir = Path(bridge_dir)
        self.candle_file = self.bridge_dir / BRIDGE_CANDLE_FILE
        self.tick_file = self.bridge_dir / BRIDGE_TICK_FILE
        self.account_file = self.bridge_dir / BRIDGE_ACCOUNT_FILE
        self._last_tick_mtime = 0.0
        self._last_candle_count = 0
        self._cached_account_info = {}

    def is_bridge_ready(self) -> Tuple[bool, str]:
        """Cek apakah direktori bridge dan minimal file tick / bar sudah ada."""
        if not self.bridge_dir.exists():
            return False, f"Direktori Common Files MT5 tidak ditemukan: {self.bridge_dir}"
        
        has_tick = self.tick_file.exists()
        has_candle = self.candle_file.exists()
        has_account = self.account_file.exists()

        if has_tick and has_candle:
            return True, "Data Bridge aktif dan terdeteksi."
        else:
            missing = []
            if not has_tick: missing.append(BRIDGE_TICK_FILE)
            if not has_candle: missing.append(BRIDGE_CANDLE_FILE)
            if not has_account: missing.append(BRIDGE_ACCOUNT_FILE)
            return False, f"Menunggu MT5: File belum ditemukan ({', '.join(missing)}). Pasang PolaN_DataBridge di MT5."

    def _safe_read_lines(self, file_path: Path, max_retries: int = 5) -> List[str]:
        """Membaca file dengan proteksi retry jika file sedang di-write oleh MT5."""
        if not file_path.exists():
            return []
        
        for attempt in range(max_retries):
            try:
                with open(file_path, "r", encoding="utf-8", errors="replace") as f:
                    return f.readlines()
            except (IOError, PermissionError):
                time.sleep(0.02 * (attempt + 1))
        return []

    def read_account_info(self) -> Dict[str, str]:
        """Membaca metadata akun, broker, spread, dan ping dari polan_account.csv."""
        lines = self._safe_read_lines(self.account_file)
        if not lines:
            return self._cached_account_info

        info = {}
        reader = csv.reader(lines)
        for row in reader:
            if len(row) >= 2:
                k, v = row[0].strip(), row[1].strip()
                if k != "key":
                    info[k] = v
        
        if info:
            self._cached_account_info = info
        return self._cached_account_info

    def read_live_tick(self) -> Optional[Dict[str, float]]:
        """
        Membaca tick realtime terkini dari polan_tick.csv.
        Returns dict: time, bid, ask, spread_price, spread_pts, ping_ms, server_time
        """
        lines = self._safe_read_lines(self.tick_file)
        if len(lines) < 2:
            return None

        header = [h.strip() for h in lines[0].split(",")]
        row = [r.strip() for r in lines[1].split(",")]
        if len(row) < len(header):
            return None

        data_raw = dict(zip(header, row))
        try:
            return {
                "time": data_raw.get("time", ""),
                "bid": float(data_raw.get("bid", 0.0)),
                "ask": float(data_raw.get("ask", 0.0)),
                "spread_price": float(data_raw.get("spread_price", 0.0)),
                "spread_pts": float(data_raw.get("spread_pts", 0.0)),
                "ping_ms": float(data_raw.get("ping_ms", 5.0)),
                "server_time": data_raw.get("server_time", "")
            }
        except ValueError:
            return None

    def read_candles(self, limit: int = 500) -> List[Dict]:
        """
        Membaca bar M1 historis dan terupdate dari polan_bridge.csv.
        Kolom: time, open, high, low, close, volume, spread_pts, bid, ask
        """
        lines = self._safe_read_lines(self.candle_file)
        if len(lines) < 2:
            return []

        header = [h.strip() for h in lines[0].split(",")]
        candles = []
        for line in lines[1:]:
            parts = [p.strip() for p in line.split(",")]
            if len(parts) >= 6:
                try:
                    c = {
                        "time": parts[0],
                        "open": float(parts[1]),
                        "high": float(parts[2]),
                        "low": float(parts[3]),
                        "close": float(parts[4]),
                        "volume": float(parts[5]),
                        "spread_pts": float(parts[6]) if len(parts) > 6 else 0.0,
                        "bid": float(parts[7]) if len(parts) > 7 else float(parts[4]),
                        "ask": float(parts[8]) if len(parts) > 8 else float(parts[4])
                    }
                    candles.append(c)
                except ValueError:
                    continue

        if limit and len(candles) > limit:
            return candles[-limit:]
        return candles

    def generate_mock_feed(self, symbol: str = "XAUUSD", base_price: float = 2740.0) -> None:
        """
        Generator data dummy jika user ingin menguji engine sebelum memasang EA ke MT5.
        Menulis file sample ke bridge dir.
        """
        self.bridge_dir.mkdir(parents=True, exist_ok=True)
        import random
        from datetime import datetime, timedelta

        # 1. Tulis account info
        with open(self.account_file, "w", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["key", "value"])
            writer.writerow(["symbol", symbol])
            writer.writerow(["server", "VTMarkets-Live 3 (Simulated)"])
            writer.writerow(["account", "DEMO"])
            writer.writerow(["balance", "1000.00"])
            writer.writerow(["leverage", "500"])
            writer.writerow(["spread_current", "38"])
            writer.writerow(["ping_ms", "28"])
            writer.writerow(["commission", "0.07"])

        # 2. Tulis 200 bar M1 sample
        now = datetime.now()
        cur_p = base_price
        with open(self.candle_file, "w", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["time","open","high","low","close","volume","spread_pts","bid","ask"])
            for i in range(200, 0, -1):
                t = now - timedelta(minutes=i)
                drift = random.uniform(-0.5, 0.5)
                o = cur_p
                h = o + random.uniform(0.1, 0.8)
                l = o - random.uniform(0.1, 0.8)
                c = o + drift
                cur_p = c
                sp = random.randint(35, 42)
                writer.writerow([
                    t.strftime("%Y.%m.%d %H:%M:%S"),
                    f"{o:.2f}", f"{h:.2f}", f"{l:.2f}", f"{c:.2f}",
                    random.randint(10, 150), sp, f"{c:.2f}", f"{c + sp*0.01:.2f}"
                ])

        # 3. Tulis tick live
        sp_price = 0.38
        with open(self.tick_file, "w", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["time","bid","ask","spread_price","spread_pts","ping_ms","server_time"])
            writer.writerow([
                now.strftime("%Y.%m.%d %H:%M:%S"),
                f"{cur_p:.2f}", f"{cur_p + sp_price:.2f}",
                f"{sp_price:.2f}", "38", "28",
                now.strftime("%Y.%m.%d %H:%M:%S")
            ])
