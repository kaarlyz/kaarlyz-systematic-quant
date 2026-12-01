"""
Pola N Baku Core Strategy Engine
Logika deterministik fraktal swing k=2 (anti-repaint), Box Range, Zone Routing (35%/65%),
Straddle OCO, dan Expired Rule sesuai Blueprint SOP.
"""

from typing import List, Dict, Optional, Tuple, Any
from config import INSTRUMENT_SPECS

class PolaNCore:
    def __init__(self, symbol: str = "XAUUSD", swing_k: int = 2, target_rr: float = 1.5):
        self.symbol = symbol
        self.swing_k = swing_k
        self.target_rr = target_rr
        self.spec = INSTRUMENT_SPECS.get(symbol, INSTRUMENT_SPECS["XAUUSD"])
        
        self.min_span = self.spec["min_span"]
        self.max_span = self.spec["max_span"]
        self.buffer = self.spec["buffer"]

        # Anti-duplikasi (One-box-one-setup)
        self.last_placed_hb: Optional[float] = None
        self.last_placed_lc: Optional[float] = None
        self.last_swing_high_idx: Optional[int] = None
        self.last_swing_low_idx: Optional[int] = None

    def find_swings(self, candles: List[Dict]) -> Tuple[List[Tuple[int, float]], List[Tuple[int, float]]]:
        """
        Mendeteksi Swing High & Swing Low secara anti-repaint (k=2).
        Hanya memeriksa bar yang sudah TERTUTUP (mulai dari index 1 ke belakang).
        """
        n = len(candles)
        if n < (self.swing_k * 2 + 1):
            return [], []

        swing_highs = []
        swing_lows = []

        # Loop sampai n - swing_k - 1 (memastikan sisi kanan sudah tertutup sempurna)
        for i in range(self.swing_k, n - self.swing_k):
            hi_val = candles[i]["high"]
            lo_val = candles[i]["low"]

            # Cek Swing High: puncak tertinggi dibanding k bar kiri dan k bar kanan
            is_sh = True
            for k in range(1, self.swing_k + 1):
                if candles[i - k]["high"] >= hi_val or candles[i + k]["high"] > hi_val:
                    is_sh = False
                    break
            if is_sh:
                swing_highs.append((i, hi_val))

            # Cek Swing Low: lembah terendah dibanding k bar kiri dan k bar kanan
            is_sl = True
            for k in range(1, self.swing_k + 1):
                if candles[i - k]["low"] <= lo_val or candles[i + k]["low"] < lo_val:
                    is_sl = False
                    break
            if is_sl:
                swing_lows.append((i, lo_val))

        return swing_highs, swing_lows

    def evaluate_setup(self, candles: List[Dict]) -> Optional[Dict[str, Any]]:
        """
        Mengevaluasi bar terkini untuk membentuk setup baru Pola N Baku:
        1. Ambil swing high (hb) dan swing low (lc) terbaru.
        2. Validasi rentang span (min_span <= span <= max_span).
        3. Cek posisi relatif harga close bar terakhir di dalam kotak.
        4. Tentukan Single Order atau Straddle.
        """
        swing_highs, swing_lows = self.find_swings(candles)
        if not swing_highs or not swing_lows:
            return None

        last_sh_idx, hb = swing_highs[-1]
        last_sl_idx, lc = swing_lows[-1]
        span = hb - lc

        # Validasi span kotak
        if span < self.min_span or span > self.max_span:
            return None

        # One-Box-One-Setup Guard: Jangan pasang order berulang di kotak yang sama
        if self.last_placed_hb == hb and self.last_placed_lc == lc:
            return None

        # Harga penutupan bar terakhir yang sudah selesai
        last_bar = candles[-1]
        close_p = last_bar["close"]
        bar_idx = len(candles) - 1
        bar_time = last_bar["time"]

        # Hitung posisi relatif (0.0 = di dasar kotak, 1.0 = di atap kotak)
        rel_pos = (close_p - lc) / span

        # Hitung jarak risiko matematis untuk target 1.5R
        # Risk Buy = Jarak dari (hb) ke (lc - buffer)
        risk_buy = (hb - (lc - self.buffer))
        # Risk Sell = Jarak dari ((hb + buffer) - lc)
        risk_sell = ((hb + self.buffer) - lc)

        setup = {
            "hb": hb,
            "lc": lc,
            "span": span,
            "rel_pos": rel_pos,
            "close_p": close_p,
            "bar_idx": bar_idx,
            "bar_time": bar_time,
            "orders": []
        }

        # SOP LANGKAH 2 & 3:
        if 0.35 <= rel_pos <= 0.65:
            # Skenario C: Harga di Tengah -> DOUBLE ORDER (STRADDLE)
            setup["type"] = "STRADDLE"
            setup["orders"].append({
                "side": "BUY",
                "trigger_p": hb,
                "sl_p": lc - self.buffer,
                "tp_p": hb + (self.target_rr * risk_buy)
            })
            setup["orders"].append({
                "side": "SELL",
                "trigger_p": lc,
                "sl_p": hb + self.buffer,
                "tp_p": lc - (self.target_rr * risk_sell)
            })
        elif rel_pos > 0.65:
            # Skenario A: Harga Dekat Atap -> SINGLE BUY STOP
            setup["type"] = "SINGLE_BUY"
            setup["orders"].append({
                "side": "BUY",
                "trigger_p": hb,
                "sl_p": lc - self.buffer,
                "tp_p": hb + (self.target_rr * risk_buy)
            })
        else:
            # Skenario B: Harga Dekat Dasar -> SINGLE SELL STOP
            setup["type"] = "SINGLE_SELL"
            setup["orders"].append({
                "side": "SELL",
                "trigger_p": lc,
                "sl_p": hb + self.buffer,
                "tp_p": lc - (self.target_rr * risk_sell)
            })

        # Tandai kotak ini agar tidak diduplikasi
        self.last_placed_hb = hb
        self.last_placed_lc = lc
        self.last_swing_high_idx = last_sh_idx
        self.last_swing_low_idx = last_sl_idx

        return setup

    def check_new_swing_event(self, candles: List[Dict]) -> bool:
        """
        Mendeteksi jika terbentuk Swing baru di bar terakhir yang tertutup.
        Digunakan oleh Expired Rule untuk membatalkan pending order yang menggantung.
        """
        swing_highs, swing_lows = self.find_swings(candles)
        if not swing_highs or not swing_lows:
            return False

        last_sh_idx, _ = swing_highs[-1]
        last_sl_idx, _ = swing_lows[-1]

        is_new_sh = (self.last_swing_high_idx is not None and last_sh_idx > self.last_swing_high_idx)
        is_new_sl = (self.last_swing_low_idx is not None and last_sl_idx > self.last_swing_low_idx)

        if is_new_sh:
            self.last_swing_high_idx = last_sh_idx
        if is_new_sl:
            self.last_swing_low_idx = last_sl_idx

        return is_new_sh or is_new_sl
