"""
The 5ers Market Spread Analyzer & Scalping Ranker
Membaca file data ekspor langsung dari MT5 (the5ers_all_spreads.csv)
dan meranking instrumen terbaik untuk scalping M1 - M15 berdasarkan Rasio Friksi.
"""

import csv
import sys
from pathlib import Path

from config import WINE_COMMON_FILES

COMMON_FILES = WINE_COMMON_FILES
SPREAD_CSV = COMMON_FILES / "the5ers_all_spreads.csv"

# Estimasi Range M15 Rata-rata (dalam Pips) untuk instrumen forex/komoditas utama
ESTIMATED_M15_RANGE = {
    "EURUSD": 14.0,
    "GBPUSD": 22.0,
    "USDJPY": 18.0,
    "USDCHF": 15.0,
    "AUDUSD": 16.0,
    "NZDUSD": 15.0,
    "USDCAD": 16.0,
    "EURJPY": 22.0,
    "GBPJPY": 32.0,
    "AUDJPY": 20.0,
    "CADJPY": 19.0,
    "CHFJPY": 20.0,
    "EURGBP": 11.0,
    "EURAUD": 24.0,
    "GBPAUD": 30.0,
    "XAUUSD": 85.0,   # ~ $0.85 per M15 bar
    "NAS100": 350.0,  # ~ 35 pts
    "US30": 300.0,
    "GER40": 250.0,
    "BTCUSD": 600.0
}

def analyze():
    if not SPREAD_CSV.exists():
        print(f"[BELUM ADA DATA MT5]")
        print(f"File {SPREAD_CSV.name} belum ditemukan di Common Files MT5.")
        print("\nCara Integrasi Langsung Detik Ini:")
        print("1. Di MetaTrader 5, lihat panel Navigator di sebelah kiri.")
        print("2. Buka folder 'Scripts' -> Double-click 'ScanAllSpreads'")
        print("   ATAU buka folder 'Experts' -> Drag 'The5ers_SpreadMonitor' ke chart sembarang.")
        print("3. Script akan otomatis memindai seluruh instrumen The 5ers dalam 1 detik.")
        print("4. Jalankan ulang script Python ini!\n")
        return

    symbols_data = []
    with open(SPREAD_CSV, "r", encoding="utf-8", errors="replace") as f:
        reader = csv.DictReader(f)
        for row in reader:
            try:
                sym = row["symbol"].strip()
                sp_pips = float(row.get("spread_pips", 0.0))
                sp_pts = float(row.get("spread_pts", 0.0))
                bid = float(row.get("bid", 0.0))
                ask = float(row.get("ask", 0.0))
                tick_val = float(row.get("tick_val", 0.0))
                
                # Hitung Scalping Friction Index (SFI)
                typical_m15 = ESTIMATED_M15_RANGE.get(sym, 20.0)
                sfi = (sp_pips / typical_m15) * 100.0 if typical_m15 > 0 else 99.0
                
                symbols_data.append({
                    "symbol": sym,
                    "spread_pips": sp_pips,
                    "spread_pts": sp_pts,
                    "bid": bid,
                    "ask": ask,
                    "tick_val": tick_val,
                    "sfi": sfi,
                    "m15_range": typical_m15
                })
            except (ValueError, KeyError):
                continue

    if not symbols_data:
        print("[KOSONG] File ada tapi tidak ada data yang terbaca.")
        return

    # Urutkan berdasarkan SFI terendah (paling ramah scalping)
    symbols_data.sort(key=lambda x: x["sfi"])

    print("=" * 88)
    print(f"   RANKING INSTRUMEN THE 5ERS TERBAIK UNTUK SCALPING M1 - M15 (LIVE FEED MT5)   ")
    print("=" * 88)
    print(f"{'Rank':<5} {'Symbol':<10} {'Spread':<12} {'M15 Range':<12} {'Friction %':<12} {'Rating':<12} {'Rekomendasi'}")
    print("-" * 88)

    for idx, item in enumerate(symbols_data, 1):
        sfi = item["sfi"]
        sp_str = f"{item['spread_pips']:.1f} pips" if item['spread_pips'] > 0 else f"{item['spread_pts']:.0f} pts"
        rng_str = f"{item['m15_range']:.1f} pips"
        
        if sfi <= 6.0:
            rating = "⭐⭐⭐⭐⭐"
            recom = "SANGAT SEMPURNA"
        elif sfi <= 10.0:
            rating = "⭐⭐⭐⭐"
            recom = "BAGUS & STABIL"
        elif sfi <= 18.0:
            rating = "⭐⭐⭐"
            recom = "CUKUP (Hati-hati M1)"
        else:
            rating = "❌"
            recom = "HINDARI (Spread Boros)"

        print(f"#{idx:<4} {item['symbol']:<10} {sp_str:<12} {rng_str:<12} {sfi:5.1f}%      {rating:<12} {recom}")

    print("=" * 88)
    print("Keterangan Friction %: Semakin kecil %, semakin sedikit cuan yang dimakan spread.")

if __name__ == "__main__":
    analyze()
