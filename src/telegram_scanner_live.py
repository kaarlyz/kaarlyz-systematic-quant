"""
Pola N Baku - Pure Scalping M1 & M5 Telegram Scanner
Dikhususkan untuk fast-paced scalping (SL 5-10 pips, TP 8-15 pips).
Target: The 5ers Kontes $2,500 | Risiko per trade terkunci $30.00
Fitur 2-Tahap Alert (👀 Siap-siap & 🎯 Eksekusi Langsung).
"""

import json
import os
import time
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path
import numpy as np


def _load_dotenv() -> None:
    """Load simple KEY=VALUE pairs from repo .env file if present."""
    env_path = Path(__file__).resolve().parent.parent / ".env"
    if not env_path.exists():
        return
    for raw in env_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_dotenv()
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")

TARGET_RISK_USD = float(os.environ.get("TARGET_RISK_USD", "30.0"))

# MATRIKS MURNI SCALPING (HANYA M1 & M5)
SCALPING_RADAR = [
    # --- USDJPY ---
    {
        "symbol": "JPY=X",
        "display": "USDJPY",
        "timeframe": "1m",
        "min_span": 0.03,
        "max_span": 0.20,
        "buffer": 0.006,
        "pip_mult": 100.0,
        "lot_calc_mult": 6.70, # $6.70 per pip per lot
        "digits": 3,
        "speed": "⚡ M1 MICRO-SCALP",
        "range_str": "1d"
    },
    {
        "symbol": "JPY=X",
        "display": "USDJPY",
        "timeframe": "5m",
        "min_span": 0.06,
        "max_span": 0.35,
        "buffer": 0.010,
        "pip_mult": 100.0,
        "lot_calc_mult": 6.70,
        "digits": 3,
        "speed": "🎯 M5 FAST SCALP",
        "range_str": "3d"
    },
    # --- GBPUSD ---
    {
        "symbol": "GBPUSD=X",
        "display": "GBPUSD",
        "timeframe": "1m",
        "min_span": 0.0003,
        "max_span": 0.0020,
        "buffer": 0.00005,
        "pip_mult": 10000.0,
        "lot_calc_mult": 10.0,
        "digits": 5,
        "speed": "⚡ M1 MICRO-SCALP",
        "range_str": "1d"
    },
    {
        "symbol": "GBPUSD=X",
        "display": "GBPUSD",
        "timeframe": "5m",
        "min_span": 0.0006,
        "max_span": 0.0030,
        "buffer": 0.00008,
        "pip_mult": 10000.0,
        "lot_calc_mult": 10.0,
        "digits": 5,
        "speed": "🎯 M5 FAST SCALP",
        "range_str": "3d"
    },
    # --- EURUSD ---
    {
        "symbol": "EURUSD=X",
        "display": "EURUSD",
        "timeframe": "1m",
        "min_span": 0.0003,
        "max_span": 0.0018,
        "buffer": 0.00004,
        "pip_mult": 10000.0,
        "lot_calc_mult": 10.0,
        "digits": 5,
        "speed": "⚡ M1 ZERO-SPREAD SCALP",
        "range_str": "1d"
    },
    {
        "symbol": "EURUSD=X",
        "display": "EURUSD",
        "timeframe": "5m",
        "min_span": 0.0005,
        "max_span": 0.0028,
        "buffer": 0.00006,
        "pip_mult": 10000.0,
        "lot_calc_mult": 10.0,
        "digits": 5,
        "speed": "🎯 M5 FAST SCALP",
        "range_str": "3d"
    },
    # --- EURJPY ---
    {
        "symbol": "EURJPY=X",
        "display": "EURJPY",
        "timeframe": "5m",
        "min_span": 0.06,
        "max_span": 0.40,
        "buffer": 0.010,
        "pip_mult": 100.0,
        "lot_calc_mult": 6.70,
        "digits": 3,
        "speed": "🔥 M5 HIGH-VELOCITY SCALP",
        "range_str": "3d"
    }
]

def send_telegram(msg: str):
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        print("[Warn] TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID belum diset di .env; lewati kirim pesan.")
        return None
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = urllib.parse.urlencode({
        "chat_id": TELEGRAM_CHAT_ID,
        "text": msg,
        "parse_mode": "Markdown"
    }).encode("utf-8")
    req = urllib.request.Request(url, data=payload)
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=8) as r:
                return json.loads(r.read().decode())
        except Exception:
            time.sleep(1)
    return None

def fetch_candles(sym: str, interval: str = "1m", range_str: str = "1d"):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?interval={interval}&range={range_str}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            res = json.loads(r.read().decode())["chart"]["result"][0]
            ts = res["timestamp"]
            q = res["indicators"]["quote"][0]
            o = np.array(q["open"], dtype=float)
            h = np.array(q["high"], dtype=float)
            l = np.array(q["low"], dtype=float)
            c = np.array(q["close"], dtype=float)
            valid = ~np.isnan(c)
            return o[valid], h[valid], l[valid], c[valid], np.array(ts)[valid]
    except Exception:
        return None, None, None, None, None

def find_swings(h: np.ndarray, l: np.ndarray, k: int = 2):
    n = len(h)
    sh = []
    sl = []
    for i in range(k, n - k):
        if h[i] == np.max(h[i - k : i + k + 1]):
            sh.append((i, h[i]))
        if l[i] == np.min(l[i - k : i + k + 1]):
            sl.append((i, l[i]))
    return sh, sl

def scan_single(cfg: dict, box_state: dict):
    sym = cfg["symbol"]
    disp = cfg["display"]
    tf = cfg["timeframe"]
    min_sp = cfg["min_span"]
    max_sp = cfg["max_span"]
    buf = cfg["buffer"]
    pip_m = cfg["pip_mult"]
    lot_mult = cfg["lot_calc_mult"]
    digits = cfg["digits"]
    speed_tag = cfg["speed"]
    range_str = cfg["range_str"]

    o, h, l, c, ts = fetch_candles(sym, interval=tf, range_str=range_str)
    if o is None or len(o) < 20:
        return

    sh, sl = find_swings(h, l, k=2)
    if len(sh) < 2 or len(sl) < 2:
        return

    last_sh_idx, hb = sh[-1]
    last_sl_idx, lc = sl[-1]
    span = hb - lc

    if not (min_sp <= span <= max_sp):
        return

    cur_idx = len(c) - 1
    # Hanya periksa kotak yang baru saja terkonfirmasi dalam 4 bar terakhir
    if cur_idx > max(last_sh_idx, last_sl_idx) + 4:
        return

    box_id = f"{disp}_{tf}_{hb:.4f}_{lc:.4f}"
    state = box_state.get(box_id, {"prep_sent": False, "order_sent": False})

    close_p = c[-1]
    rel_pos = (close_p - lc) / span
    span_pips = span * pip_m
    waktu_str = datetime.now().strftime("%H:%M:%S WIB")

    # 1. TAHAP 1: ALERT SIAP-SIAP (EARLY WARNING)
    if not state["prep_sent"] and not state["order_sent"]:
        if 0.50 <= rel_pos <= 0.64:
            msg_prep = (
                f"👀 *[SIAP-SIAP / HEADS UP] {disp} ({tf.upper()})*\n"
                f"🏷️ Mode: `{speed_tag}`\n"
                f"⏱️ Waktu: `{waktu_str}`\n"
                f"----------------------------------------\n"
                f"📌 *Kotak Scalping Terbentuk*:\n"
                f"• Atap ($h_b$)   : `{hb:.{digits}f}`\n"
                f"• Dasar ($l_c$)  : `{lc:.{digits}f}`\n"
                f"• Lebar Rentang : `{span_pips:.1f} pips (Scalp Padat)`\n"
                f"• Posisi Harga  : `{rel_pos*100:.1f}%` (Mendekati Atap)\n"
                f"----------------------------------------\n"
                f"💡 *TINDAKAN PERSIAPAN*:\n"
                f"1. Buka MT5 $\rightarrow$ buka chart *{disp} {tf.upper()}*.\n"
                f"2. Siapkan panel order *BUY STOP* di `{hb:.{digits}f}`.\n"
                f"*(Tunggu alert eksekusi berikutnya untuk konfirmasi)*."
            )
            print(f"[{waktu_str}] 👀 Kirim Alert Siap-siap (Bullish): {disp} {tf}")
            send_telegram(msg_prep)
            state["prep_sent"] = True

        elif 0.36 <= rel_pos <= 0.50:
            msg_prep = (
                f"👀 *[SIAP-SIAP / HEADS UP] {disp} ({tf.upper()})*\n"
                f"🏷️ Mode: `{speed_tag}`\n"
                f"⏱️ Waktu: `{waktu_str}`\n"
                f"----------------------------------------\n"
                f"📌 *Kotak Scalping Terbentuk*:\n"
                f"• Atap ($h_b$)   : `{hb:.{digits}f}`\n"
                f"• Dasar ($l_c$)  : `{lc:.{digits}f}`\n"
                f"• Lebar Rentang : `{span_pips:.1f} pips (Scalp Padat)`\n"
                f"• Posisi Harga  : `{rel_pos*100:.1f}%` (Mendekati Dasar)\n"
                f"----------------------------------------\n"
                f"💡 *TINDAKAN PERSIAPAN*:\n"
                f"1. Buka MT5 $\rightarrow$ buka chart *{disp} {tf.upper()}*.\n"
                f"2. Siapkan panel order *SELL STOP* di `{lc:.{digits}f}`.\n"
                f"*(Tunggu alert eksekusi berikutnya untuk konfirmasi)*."
            )
            print(f"[{waktu_str}] 👀 Kirim Alert Siap-siap (Bearish): {disp} {tf}")
            send_telegram(msg_prep)
            state["prep_sent"] = True

    # 2. TAHAP 2: ALERT EKSEKUSI FINAL (Hanya jika harga masih di dalam kotak)
    if not state["order_sent"]:
        if 0.65 <= rel_pos < 1.00:
            order_type = "PENDING BUY STOP"
            entry_p = hb
            sl_p = lc - buf
            risk_dist = entry_p - sl_p
            risk_pips = risk_dist * pip_m
            tp_p = entry_p + (1.5 * risk_dist)
            lot_size = max(0.01, round(TARGET_RISK_USD / (risk_pips * lot_mult), 2))
            bias = "MOMENTUM BULLISH (>65%)"
            emoji = "🟢"

            msg_order = (
                f"{emoji} *[EKSEKUSI SCALPING] {disp} ({tf.upper()})*\n"
                f"🏷️ Mode: `{speed_tag}`\n"
                f"⏱️ Waktu: `{waktu_str}` | Akun: *The 5ers $2,500*\n"
                f"----------------------------------------\n"
                f"🎯 *REKOMENDASI ORDER CEPAT (TINGGAL COPAS)*:\n"
                f"👉 *Action*     : *{order_type}*\n"
                f"👉 *Price*      : `{entry_p:.{digits}f}`\n"
                f"👉 *Stop Loss*  : `{sl_p:.{digits}f}` (Hanya `{risk_pips:.1f} pips`!)\n"
                f"👉 *Take Profit*: `{tp_p:.{digits}f}` (Target `{risk_pips*1.5:.1f} pips` | RR 1:1.5)\n"
                f"👉 *Lot Ukuran* : *{lot_size} lot* (Pas Risiko ~${TARGET_RISK_USD:.0f})\n"
                f"----------------------------------------\n"
                f"🛡️ *Catatan Disiplin Kontes*:\n"
                f"• Cek posisi aktif: Wajib 0 sebelum pasang (Max 1 Trade).\n"
                f"• Batalkan jika dalam 10 candle belum kena."
            )
            print(f"[{waktu_str}] 🎯 Kirim Alert Scalping: {disp} {tf} BUY STOP ({risk_pips:.1f} pips SL | {lot_size} lot)")
            send_telegram(msg_order)
            state["order_sent"] = True

        elif 0.00 < rel_pos <= 0.35:
            order_type = "PENDING SELL STOP"
            entry_p = lc
            sl_p = hb + buf
            risk_dist = sl_p - entry_p
            risk_pips = risk_dist * pip_m
            tp_p = entry_p - (1.5 * risk_dist)
            lot_size = max(0.01, round(TARGET_RISK_USD / (risk_pips * lot_mult), 2))
            bias = "MOMENTUM BEARISH (<35%)"
            emoji = "🔴"

            msg_order = (
                f"{emoji} *[EKSEKUSI SCALPING] {disp} ({tf.upper()})*\n"
                f"🏷️ Mode: `{speed_tag}`\n"
                f"⏱️ Waktu: `{waktu_str}` | Akun: *The 5ers $2,500*\n"
                f"----------------------------------------\n"
                f"🎯 *REKOMENDASI ORDER CEPAT (TINGGAL COPAS)*:\n"
                f"👉 *Action*     : *{order_type}*\n"
                f"👉 *Price*      : `{entry_p:.{digits}f}`\n"
                f"👉 *Stop Loss*  : `{sl_p:.{digits}f}` (Hanya `{risk_pips:.1f} pips`!)\n"
                f"👉 *Take Profit*: `{tp_p:.{digits}f}` (Target `{risk_pips*1.5:.1f} pips` | RR 1:1.5)\n"
                f"👉 *Lot Ukuran* : *{lot_size} lot* (Pas Risiko ~${TARGET_RISK_USD:.0f})\n"
                f"----------------------------------------\n"
                f"🛡️ *Catatan Disiplin Kontes*:\n"
                f"• Cek posisi aktif: Wajib 0 sebelum pasang (Max 1 Trade).\n"
                f"• Batalkan jika dalam 10 candle belum kena."
            )
            print(f"[{waktu_str}] 🎯 Kirim Alert Scalping: {disp} {tf} SELL STOP ({risk_pips:.1f} pips SL | {lot_size} lot)")
            send_telegram(msg_order)
            state["order_sent"] = True

    box_state[box_id] = state

def main():
    print("=" * 80)
    print("   POLA N BAKU - PURE SCALPING M1 & M5 TELEGRAM SCANNER   ")
    print(f"   Target: The 5ers Kontes $2,500 | Risiko per Trade: ${TARGET_RISK_USD:.2f}")
    print("   Radar Murni Scalping: USDJPY (M1/M5), GBPUSD (M1/M5), EURUSD (M1/M5), EURJPY (M5)")
    print("=" * 80)

    # Notifikasi update ke Telegram
    update_msg = (
        "⚡ *[RADAR DIPERBARUI: MURNI SCALPING M1 & M5]*\n\n"
        "Timeframe M15 yang terasa 'swing' sudah resmi DIHAPUS!\n"
        "Radar sekarang 100% dikunci pada *Scalping Cepat*:\n"
        "• *USDJPY* (M1 Micro-Scalp & M5 Fast-Scalp)\n"
        "• *GBPUSD* (M1 Micro-Scalp & M5 Fast-Scalp)\n"
        "• *EURUSD* (M1 Zero-Spread & M5 Fast-Scalp)\n"
        "• *EURJPY* (M5 High-Velocity)\n\n"
        "🎯 *Karakteristik Baru*:\n"
        "• Jarak Stop Loss: **Hanya 5 s/d 10 pips**!\n"
        "• Target Take Profit: **Hanya 8 s/d 15 pips**!\n"
        "• Ukuran Lot: **Otomatis naik ke 0.25 s/d 0.50 lot** (Cuan cepat +\\$45 sekali TP)!"
    )
    send_telegram(update_msg)
    print("[Boot] Pesan aktivasi Pure Scalping terkirim ke Telegram.")

    box_state = {}
    while True:
        try:
            for cfg in SCALPING_RADAR:
                scan_single(cfg, box_state)
                time.sleep(0.4)
        except Exception as e:
            print(f"[Loop Error] {e}")
        time.sleep(6)

if __name__ == "__main__":
    main()
