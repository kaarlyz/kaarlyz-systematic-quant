"""
Pola N Baku - Live Forward-Testing & Paper Engine
Menghubungkan Feed Realtime VT Markets Live (MT5 via Wine) ke Mesin Paper Trading Python.
Mencerminkan 100% perilaku akun Live (Spread Dinamis, Slippage Dinamis, Komisi ECN, Expired Rule OCO).
"""

import sys
import time
import argparse
import json
from datetime import datetime
from pathlib import Path

# Impor modul lokal
from config import INSTRUMENT_SPECS, BROKER_PROFILES, REPORTS_DIR, DATA_DIR, WINE_COMMON_FILES
from mt5_bridge import MT5BridgeReader
from dynamic_friction import DynamicFrictionModel
from virtual_portfolio import VirtualPortfolio
from polan_core import PolaNCore

# Warna ANSI untuk Terminal Dashboard
class Colors:
    HEADER = '\033[95m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    GREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'
    DIM = '\033[2m'

def clear_screen():
    sys.stdout.write("\033[2J\033[H")
    sys.stdout.flush()

def format_currency(val: float, is_cent: bool) -> str:
    if is_cent:
        return f"{val:,.2f} USC (${val/100:,.2f})"
    return f"${val:,.2f}"

def render_dashboard(
    symbol: str,
    profile_name: str,
    acc_info: dict,
    tick: dict,
    setup: dict,
    portfolio: VirtualPortfolio,
    friction_model: DynamicFrictionModel,
    slippage: float,
    status_msg: str = "STREAMING AKTIF"
):
    stats = portfolio.get_summary_stats()
    is_cent = portfolio.profile.get("is_cent_account", True)
    server_str = acc_info.get("server", "VTMarkets-Live 3 (Direct)")
    ping_str = f"{tick.get('ping_ms', 0):.0f} ms"
    spread_pts = tick.get("spread_pts", 0)
    spread_price = tick.get("spread_price", 0.0)

    bid = tick.get("bid", 0.0)
    ask = tick.get("ask", 0.0)

    clear_screen()
    print(f"{Colors.BOLD}{Colors.CYAN}========================================================================================{Colors.ENDC}")
    print(f"{Colors.BOLD}   POLA N BAKU - LIVE FORWARD-TEST PAPER ENGINE (VT MARKETS LIVE STREAM)   {Colors.ENDC}")
    print(f"{Colors.BOLD}{Colors.CYAN}========================================================================================{Colors.ENDC}")

    # Baris 1: Status Koneksi MT5
    print(f" {Colors.BOLD}Koneksi MT5{Colors.ENDC}    : {Colors.GREEN}{server_str}{Colors.ENDC} | Akun: {acc_info.get('account', 'DEMO')} | Ping: {Colors.WARNING}{ping_str}{Colors.ENDC} | Status: {Colors.GREEN}{status_msg}{Colors.ENDC}")
    print(f" {Colors.BOLD}Instrumen{Colors.ENDC}      : {Colors.BOLD}{symbol}{Colors.ENDC} | Bid: {bid:.2f} | Ask: {ask:.2f} | Spread: {spread_pts:.0f} pts (${spread_price:.2f})")
    print(f" {Colors.BOLD}Friksi Dinamis{Colors.ENDC} : Slippage Real: ${slippage:.3f} | Komisi: ${friction_model.comm_per_lot:.2f}/lot ECN")
    print(f"{Colors.DIM}----------------------------------------------------------------------------------------{Colors.ENDC}")

    # Baris 2: Kotak Pola N Baku
    if setup:
        hb = setup.get("hb", 0.0)
        lc = setup.get("lc", 0.0)
        span = setup.get("span", 0.0)
        pos_pct = setup.get("rel_pos", 0.5) * 100
        stype = setup.get("type", "SCANNING")
        print(f" {Colors.BOLD}Kotak Pola N{Colors.ENDC}   : Atap (hb): {Colors.GREEN}{hb:.2f}{Colors.ENDC} | Dasar (lc): {Colors.FAIL}{lc:.2f}{Colors.ENDC} | Span: ${span:.2f}")
        print(f" {Colors.BOLD}Posisi Harga{Colors.ENDC}   : {pos_pct:.1f}% dalam kotak -> Mode Setup: {Colors.BOLD}{Colors.YELLOW if 'STRADDLE' in stype else Colors.CYAN}{stype}{Colors.ENDC}")
    else:
        print(f" {Colors.BOLD}Kotak Pola N{Colors.ENDC}   : Menunggu pembentukan Swing High/Low k=2 baru...")
    print(f"{Colors.DIM}----------------------------------------------------------------------------------------{Colors.ENDC}")

    # Baris 3: Status Portofolio Virtual
    bal_str = format_currency(stats["balance"], is_cent)
    eq_str = format_currency(stats["equity"], is_cent)
    float_pnl = stats["equity"] - stats["balance"]
    pnl_color = Colors.GREEN if float_pnl >= 0 else Colors.FAIL
    pnl_str = f"{pnl_color}{format_currency(float_pnl, is_cent)}{Colors.ENDC}"
    cuan_str = f"{pnl_color}{format_currency(stats['net_pnl'], is_cent)}{Colors.ENDC}"

    print(f" {Colors.BOLD}Portofolio{Colors.ENDC}     : Saldo: {bal_str} | Equity: {eq_str} | Floating: {pnl_str}")
    print(f" {Colors.BOLD}Kinerja{Colors.ENDC}        : Total Trade: {stats['total_trades']} (W:{stats['wins']} L:{stats['losses']}) | WR: {stats['win_rate']:.1f}% | PF: {stats['profit_factor']:.2f} | Net R: {stats['total_r']:+.2f} R")
    print(f" {Colors.BOLD}Net Keuntungan{Colors.ENDC} : {cuan_str}")
    print(f"{Colors.DIM}----------------------------------------------------------------------------------------{Colors.ENDC}")

    # Baris 4: Active Orders & Open Positions
    if portfolio.pending_orders:
        print(f" {Colors.BOLD}Pending Orders ({len(portfolio.pending_orders)}) [SOP OCO & Expired Rule]:{Colors.ENDC}")
        for o in portfolio.pending_orders:
            side_col = Colors.GREEN if o["side"] == "BUY" else Colors.FAIL
            print(f"   * [{o['order_id']}] {side_col}{o['order_type']}{Colors.ENDC} @ {o['trigger_p']:.2f} | SL: {o['sl_p']:.2f} | TP: {o['tp_p']:.2f} (Umur: {o.get('age', 0)} bar)")
    else:
        print(f" {Colors.DIM}Pending Orders: Tidak ada order gantung.{Colors.ENDC}")

    if portfolio.open_positions:
        print(f" {Colors.BOLD}Open Positions ({len(portfolio.open_positions)}):{Colors.ENDC}")
        for p in portfolio.open_positions:
            side_col = Colors.GREEN if p["side"] == "BUY" else Colors.FAIL
            print(f"   * [{p['pos_id']}] {side_col}{p['side']}{Colors.ENDC} {p['lot_size']} lot @ {p['entry_p']:.2f} | SL: {p['sl_p']:.2f} | TP: {p['tp_p']:.2f}")
    else:
        print(f" {Colors.DIM}Open Positions: Standby menunggu trigger.{Colors.ENDC}")

    print(f"{Colors.DIM}----------------------------------------------------------------------------------------{Colors.ENDC}")

    # Baris 5: Riwayat Trade Terakhir
    if portfolio.closed_trades:
        print(f" {Colors.BOLD}Riwayat Trade Terakhir (5 Transaksi):{Colors.ENDC}")
        for t in portfolio.closed_trades[-5:]:
            r_col = Colors.GREEN if t["pnl"] > 0 else Colors.FAIL
            print(f"   * [{t['close_time']}] {t['side']} @ {t['entry_p']:.2f} -> {t['exit_p']:.2f} ({t['exit_reason']}) | PnL: {r_col}{t['pnl']:+.2f}{Colors.ENDC} ({t['r_mult']:+.1f}R)")
    else:
        print(f" {Colors.DIM}Riwayat Trade: Belum ada transaksi yang tertutup.{Colors.ENDC}")

    print(f"{Colors.BOLD}{Colors.CYAN}========================================================================================{Colors.ENDC}")
    print(f"{Colors.DIM}Tekan Ctrl+C untuk berhenti dan menyimpan laporan audit.{Colors.ENDC}")

def save_audit_report(portfolio: VirtualPortfolio, filename: str = "live_paper_report.json"):
    stats = portfolio.get_summary_stats()
    stats["generated_at"] = datetime.now().isoformat()
    stats["closed_trades_history"] = portfolio.closed_trades
    out_file = REPORTS_DIR / filename
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(stats, f, indent=2)
    print(f"\n[Audit Report] Laporan tersimpan di: {out_file}")

def main():
    parser = argparse.ArgumentParser(description="Pola N Baku Live Paper Trading Engine")
    parser.add_argument("--symbol", default="XAUUSD", help="Instrumen trading (XAUUSD, NAS100, BTCUSD)")
    parser.add_argument("--profile", default="vt_markets_cent", help="Profil akun (vt_markets_cent, the_5ers_2.5k, ftmo_10k)")
    parser.add_argument("--demo", action="store_true", help="Gunakan mock live generator jika MT5 belum dipasang EA")
    parser.add_argument("--interval", type=float, default=0.5, help="Interval loop pengecekan tick (detik)")
    parser.add_argument("--seed-only", action="store_true", help="Hanya jalankan seed 500 bar lalu selesai")
    args = parser.parse_args()

    symbol = args.symbol.upper()
    profile_name = args.profile

    print(f"Inisialisasi Paper Engine untuk {symbol} | Profil: {profile_name}...")
    bridge = MT5BridgeReader()
    friction = DynamicFrictionModel(symbol=symbol)
    portfolio = VirtualPortfolio(profile_name=profile_name, symbol=symbol)
    core = PolaNCore(symbol=symbol, swing_k=2, target_rr=1.5)

    is_ready, msg = bridge.is_bridge_ready()
    if not is_ready:
        if args.demo:
            print(f"[Demo Mode Aktif] Menghasilkan data simulasi live...")
            bridge.generate_mock_feed(symbol=symbol)
        else:
            print(f"\n{Colors.WARNING}[PERINGATAN]{Colors.ENDC} {msg}")
            print(f"Instruksi:")
            print(f"1. Buka MT5 di Wine.")
            print(f"2. Buka chart {symbol} M1.")
            print(f"3. Pasang Expert Advisor 'PolaN_DataBridge' ke chart.")
            print(f"4. ATAU jalankan engine ini dengan flag '--demo' untuk uji coba simulasi mandiri:\n   python3 src/paper_engine_live.py --demo\n")
            ans = input("Apakah ingin menjalankan mode simulasi otomatis (--demo) sekarang? (y/n): ").strip().lower()
            if ans == 'y':
                bridge.generate_mock_feed(symbol=symbol)
            else:
                sys.exit(0)

    # 1. Baca metadata akun broker
    acc_info = bridge.read_account_info()
    last_candle_len = 0
    current_setup = None
    slippage = friction.base_slippage

    print("Memulai stream realtime...")
    time.sleep(1)

    try:
        while True:
            # 1. Baca Tick Live
            tick = bridge.read_live_tick()
            if not tick:
                time.sleep(args.interval)
                continue

            # Hitung Dynamic Spread & Dynamic Slippage dari tick VT Markets riil
            spread_p = friction.compute_dynamic_spread(tick)
            ping_ms = tick.get("ping_ms", 25.0)
            slippage = friction.compute_dynamic_slippage(ping_ms=ping_ms)
            comm = friction.calculate_commission(portfolio.profile["default_lot"])

            # 2. Proses Tick di Portofolio (Cek fill order & SL/TP)
            tick_events = portfolio.process_tick(
                bid=tick["bid"],
                ask=tick["ask"],
                spread_price=spread_p,
                slippage=slippage,
                commission=comm,
                tick_time=tick.get("time", "")
            )

            # 3. Baca Candle Bars M1
            candles = bridge.read_candles(limit=300)
            cur_candle_len = len(candles)

            # Jika ada candle M1 baru yang baru saja ditutup
            if cur_candle_len > last_candle_len and cur_candle_len > 10:
                last_candle_len = cur_candle_len
                cur_bar_idx = cur_candle_len - 1

                # Cek apakah ada Swing baru yang terbentuk (Expired Rule!)
                new_swing = core.check_new_swing_event(candles)
                
                # SOP LANGKAH 4: Batalkan pending order jika swing baru terbentuk atau timeout 15 bars
                cancelled = portfolio.check_expired_rules(cur_bar_idx, new_swing_detected=new_swing)

                # Evaluasi apakah terbentuk Setup Pola N Baku baru
                if len(portfolio.open_positions) == 0 and len(portfolio.pending_orders) == 0:
                    new_setup = core.evaluate_setup(candles)
                    if new_setup:
                        current_setup = new_setup
                        # Buat straddle pair_id jika ada 2 order
                        pair_id = f"straddle_{cur_bar_idx}" if len(new_setup["orders"]) > 1 else None
                        for ord_spec in new_setup["orders"]:
                            portfolio.place_order(
                                side=ord_spec["side"],
                                trigger_p=ord_spec["trigger_p"],
                                sl_p=ord_spec["sl_p"],
                                tp_p=ord_spec["tp_p"],
                                pair_id=pair_id,
                                bar_idx=cur_bar_idx,
                                bar_time=new_setup["bar_time"]
                            )

            # Update umur pending orders
            for o in portfolio.pending_orders:
                o["age"] = max(0, last_candle_len - 1 - o["bar_idx"])

            # Render Dashboard ANSI
            render_dashboard(
                symbol=symbol,
                profile_name=profile_name,
                acc_info=acc_info,
                tick=tick,
                setup=current_setup,
                portfolio=portfolio,
                friction_model=friction,
                slippage=slippage
            )

            if args.seed_only:
                break

            time.sleep(args.interval)

    except KeyboardInterrupt:
        print("\n[Berhenti] Engine dihentikan oleh user.")
    finally:
        save_audit_report(portfolio)

if __name__ == "__main__":
    main()
