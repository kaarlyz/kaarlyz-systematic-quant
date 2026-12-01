"""
Dynamic Friction Module: Pola N Baku
Menghitung friksi riil (Spread Dinamis, Slippage Dinamis berbasis Ping & Volatilitas, Komisi ECN).
"""

from typing import Dict, Any
from config import INSTRUMENT_SPECS

class DynamicFrictionModel:
    def __init__(self, symbol: str = "XAUUSD"):
        self.symbol = symbol
        self.spec = INSTRUMENT_SPECS.get(symbol, INSTRUMENT_SPECS["XAUUSD"])
        self.base_slippage = self.spec["base_slippage"]
        self.point = self.spec["point"]
        self.comm_per_lot = self.spec["comm_per_lot"]

    def compute_dynamic_spread(self, tick: Dict[str, Any]) -> float:
        """
        Menghitung spread riil terkini.
        Jika spread_price tersedia di tick dari broker, gunakan langsung.
        Jika tidak, konversikan spread_pts * point.
        """
        if "spread_price" in tick and tick["spread_price"] > 0:
            return float(tick["spread_price"])
        elif "spread_pts" in tick and tick["spread_pts"] > 0:
            return float(tick["spread_pts"]) * self.point
        elif "ask" in tick and "bid" in tick:
            return max(self.point, float(tick["ask"]) - float(tick["bid"]))
        return 0.38  # Default XAUUSD jika feed kosong

    def compute_dynamic_slippage(
        self, 
        ping_ms: float = 25.0, 
        current_bar_range: float = 1.0, 
        typical_bar_range: float = 1.2
    ) -> float:
        """
        Menghitung slippage dinamis yang mencerminkan eksekusi riil di Live Server:
        1. Ping Latency Component: Semakin tinggi ping ke VT Markets, semakin besar drift harga.
        2. Volatility Component: Jika candle sedang meledak kencang, slippage membesar proporsional.
        """
        # Komponen ping (skala 50ms = 1x base multiplier)
        ping_ratio = max(0.5, ping_ms / 50.0)
        
        # Komponen volatilitas bar (jika bar range > typical range, slippage naik)
        if typical_bar_range > 0:
            vol_ratio = max(0.8, min(3.0, current_bar_range / typical_bar_range))
        else:
            vol_ratio = 1.0

        dynamic_slip = self.base_slippage * (0.6 * ping_ratio + 0.4 * vol_ratio)
        return round(dynamic_slip, self.spec["digits"] + 1)

    def calculate_commission(self, lot_size: float) -> float:
        """Menghitung komisi ECN (round-turn) sesuai volume lot."""
        return round(lot_size * self.comm_per_lot, 4)
