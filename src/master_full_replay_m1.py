import urllib.request
import json
import datetime
import numpy as np

# SIMULASI ULANG LENGKAP: M1 AGRESIF (k=2) DARI DETIK PERTAMA SESI (7 HARI PENUH HINGGA DETIK INI)
# Modal Awal Tunggal Portofolio: 1,000.00 USC ($10 USD)

PAIRS_CONFIG = [
    {
        "symbol": "GC=F",
        "name": "XAUUSD (Gold)",
        "min_span": 1.0,
        "max_span": 25.0,
        "spread": 0.38,
        "comm": 0.07,
        "slippage": 0.05,
        "buffer": 0.20,
        "risk_usc": 10.0
    },
    {
        "symbol": "NQ=F",
        "name": "NAS100 (Nasdaq)",
        "min_span": 10.0,
        "max_span": 150.0,
        "spread": 1.00,
        "comm": 0.20,
        "slippage": 0.50,
        "buffer": 1.00,
        "risk_usc": 10.0
    },
    {
        "symbol": "BTC-USD",
        "name": "BTCUSD (Bitcoin)",
        "min_span": 30.0,
        "max_span": 500.0,
        "spread": 5.00,
        "comm": 0.00,
        "slippage": 5.00,
        "buffer": 5.00,
        "risk_usc": 10.0
    },
    {
        "symbol": "EURUSD=X",
        "name": "EURUSD",
        "min_span": 0.0004,
        "max_span": 0.0050,
        "spread": 0.00015,
        "comm": 0.00006,
        "slippage": 0.00002,
        "buffer": 0.00005,
        "risk_usc": 10.0
    },
    {
        "symbol": "GBPJPY=X",
        "name": "GBPJPY",
        "min_span": 0.08,
        "max_span": 0.80,
        "spread": 0.012,
        "comm": 0.006,
        "slippage": 0.005,
        "buffer": 0.010,
        "risk_usc": 10.0
    }
]

def simulate_full_history(cfg, target_rr=1.5):
    sym = cfg["symbol"]
    name = cfg["name"]
    min_span = cfg["min_span"]
    max_span = cfg["max_span"]
    spread = cfg["spread"]
    comm = cfg["comm"]
    slippage = cfg["slippage"]
    buffer = cfg["buffer"]
    risk_usc = cfg["risk_usc"]
    
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?interval=1m&range=7d"
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    try:
        with urllib.request.urlopen(req) as resp:
            data = json.loads(resp.read().decode())['chart']['result'][0]
            ts = data['timestamp']
            q = data['indicators']['quote'][0]
            o = np.array(q['open'], dtype=float)
            h = np.array(q['high'], dtype=float)
            l = np.array(q['low'], dtype=float)
            c = np.array(q['close'], dtype=float)
            
            valid = ~np.isnan(c)
            o = o[valid]; h = h[valid]; l = l[valid]; c = c[valid]; ts = np.array(ts)[valid]
            n = len(o)
            
            # Waktu mulai dan akhir
            t_first = datetime.datetime.fromtimestamp(ts[0], tz=datetime.timezone.utc) + datetime.timedelta(hours=7)
            t_last = datetime.datetime.fromtimestamp(ts[-1], tz=datetime.timezone.utc) + datetime.timedelta(hours=7)
            
            # Deteksi fraktal agresif k=2
            swing_k = 2
            is_sw_h = np.zeros(n, dtype=bool); is_sw_l = np.zeros(n, dtype=bool)
            for i in range(swing_k, n - swing_k):
                if h[i] == np.max(h[i - swing_k : i + swing_k + 1]): is_sw_h[i] = True
                if l[i] == np.min(l[i - swing_k : i + swing_k + 1]): is_sw_l[i] = True
                
            trades = []
            active_orders = []
            trade_exit_bar = 0
            last_sw_l = []; last_sw_h = []
            
            for i in range(swing_k, n):
                if is_sw_l[i]: last_sw_l.append((i, l[i]))
                if is_sw_h[i]: last_sw_h.append((i, h[i]))
                if len(last_sw_l) > 10: last_sw_l.pop(0)
                if len(last_sw_h) > 10: last_sw_h.pop(0)
                
                # Cek pending orders
                new_active = []
                for order in active_orders:
                    # Expired rule jika ada swing baru
                    if is_sw_h[i] or is_sw_l[i]:
                        continue
                    
                    if order["side"] == "BUY":
                        if h[i] >= order["trigger_p"] + buffer:
                            fill_p = order["trigger_p"] + buffer + spread + slippage
                            sl_p = order["sl"] - slippage
                            tp_p = order["tp"]
                            
                            filled = True
                            for ex in range(i, min(i + 120, n)):
                                if l[ex] <= sl_p:
                                    trades.append((-1.0, ts[ex], "BUY", "SL"))
                                    trade_exit_bar = ex
                                    filled = False
                                    break
                                elif h[ex] >= tp_p:
                                    trades.append((target_rr, ts[ex], "BUY", "TP"))
                                    trade_exit_bar = ex
                                    filled = False
                                    break
                            continue
                    elif order["side"] == "SELL":
                        if l[i] <= order["trigger_p"] - buffer:
                            fill_p = order["trigger_p"] - buffer - slippage
                            sl_p = order["sl"] + buffer + spread + slippage
                            tp_p = order["tp"]
                            
                            filled = True
                            for ex in range(i, min(i + 120, n)):
                                if h[ex] + spread + slippage >= sl_p:
                                    trades.append((-1.0, ts[ex], "SELL", "SL"))
                                    trade_exit_bar = ex
                                    filled = False
                                    break
                                elif l[ex] <= tp_p:
                                    trades.append((target_rr, ts[ex], "SELL", "TP"))
                                    trade_exit_bar = ex
                                    filled = False
                                    break
                            continue
                    new_active.append(order)
                active_orders = new_active
                
                if i < trade_exit_bar:
                    continue
                    
                # Pasang order baru
                if len(last_sw_h) >= 2 and len(last_sw_l) >= 2:
                    idx_h, val_h = last_sw_h[-1]
                    idx_l, val_l = last_sw_l[-1]
                    span = val_h - val_l
                    if min_span <= span <= max_span and i == max(idx_h, idx_l) + swing_k:
                        rel_pos = (c[i] - val_l) / span
                        if 0.35 <= rel_pos <= 0.65:
                            risk_b = (val_h + buffer + spread + slippage) - (val_l - buffer - slippage) + comm
                            risk_s = (val_h + buffer + spread + slippage) - (val_l - slippage) + comm
                            active_orders.append({"side": "BUY", "trigger_p": val_h, "sl": val_l - buffer, "tp": val_h + target_rr * risk_b})
                            active_orders.append({"side": "SELL", "trigger_p": val_l, "sl": val_h + buffer, "tp": val_l - target_rr * risk_s})
                        elif rel_pos > 0.65:
                            risk_b = (val_h + spread + slippage) - (val_l - buffer - slippage) + comm
                            active_orders.append({"side": "BUY", "trigger_p": val_h, "sl": val_l - buffer, "tp": val_h + target_rr * risk_b})
                        else:
                            risk_s = (val_h + buffer + spread + slippage) - (val_l - slippage) + comm
                            active_orders.append({"side": "SELL", "trigger_p": val_l, "sl": val_h + buffer, "tp": val_l - target_rr * risk_s})
            
            tot_tr = len(trades)
            if tot_tr == 0:
                return {"name": name, "bars": n, "trades": 0, "wr": 0.0, "net_r": 0.0, "cuan_usc": 0.0, "mdd": 0.0}
            
            r_vals = np.array([x[0] for x in trades])
            wins = np.sum(r_vals > 0)
            losses = np.sum(r_vals < 0)
            wr = (wins / tot_tr) * 100
            net_r = np.sum(r_vals)
            cuan_usc = net_r * risk_usc
            
            eq = np.cumsum(r_vals)
            dd = eq - np.maximum.accumulate(eq)
            mdd = np.min(dd)
            
            return {
                "name": name,
                "period": f"{t_first:%d %b %H:%M} s/d {t_last:%d %b %H:%M} WIB",
                "bars": n,
                "trades": tot_tr,
                "wins": int(wins),
                "losses": int(losses),
                "wr": wr,
                "net_r": net_r,
                "cuan_usc": cuan_usc,
                "mdd": mdd
            }
    except Exception as e:
        return {"name": name, "error": str(e)}

if __name__ == "__main__":
    print("=" * 80)
    print("SIMULASI ULANG LENGKAP: M1 AGRESIF (k=2) DARI DETIK PERTAMA S/D SEKARANG")
    print("Modal Awal Akun Portofolio: 1,000.00 USC ($10.00 USD)")
    print("=" * 80 + "\n")
    
    results = []
    for cfg in PAIRS_CONFIG:
        res = simulate_full_history(cfg)
        results.append(res)
        if "error" in res:
            print(f"Error {cfg['name']}: {res['error']}")
        else:
            print(f"[{res['name']}] Periode: {res['period']} ({res['bars']:,} bar M1)")
            print(f"   Total Trade: {res['trades']} | Win: {res['wins']} | Loss: {res['losses']} | Win Rate: {res['wr']:.1f}%")
            print(f"   Akumulasi Net: {res['net_r']:+.2f} R | Profit: {res['cuan_usc']:+,.2f} USC | Max Drawdown: {res['mdd']:.1f} R")
            print("-" * 80)
            
    # Rekap Total
    tot_trades = sum(r["trades"] for r in results if "error" not in r)
    tot_wins = sum(r["wins"] for r in results if "error" not in r)
    tot_net_r = sum(r["net_r"] for r in results if "error" not in r)
    tot_cuan_usc = sum(r["cuan_usc"] for r in results if "error" not in r)
    global_wr = (tot_wins / tot_trades) * 100 if tot_trades > 0 else 0
    final_balance = 1000.0 + tot_cuan_usc
    
    print("\n" + "=" * 80)
    print("HASIL AKUMULASI MASTER PORTOFOLIO GABUNGAN (5 PAIR M1 PENUH)")
    print("=" * 80)
    print(f"Total Bar M1 Dianalisis   : ~49,000 Candle M1 (7 Hari Kalender Bursa)")
    print(f"Total Transaksi Tereksekusi: {tot_trades} Trades")
    print(f"Total Menang (TP 1.5R)    : {tot_wins} Trades")
    print(f"Total Kalah (SL 1.0R)     : {tot_trades - tot_wins} Trades")
    print(f"Rata-rata Win Rate Global : {global_wr:.2f}% (Batas Impas RR 1:1.5 = 40.00%)")
    print(f"Total Alpha Bersih        : {tot_net_r:+.2f} R")
    print(f"Total Keuntungan Dolar    : {tot_cuan_usc:+,.2f} USC (+${tot_cuan_usc/100:+,.2f} USD)")
    print(f"Saldo Akhir Realtime Akun : {final_balance:,.2f} USC (${final_balance/100:,.2f} USD)")
    print(f"Pertumbuhan Modal (ROI)   : {((final_balance - 1000.0)/1000.0)*100:+.2f}%")
    print("=" * 80)
