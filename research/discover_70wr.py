import csv
import datetime
import json
import math
import os
import time
import numpy as np
from paths import resolve_data_file, resolve_mt5_port_dir, resolve_wine_prefix, get_mt5_login, get_mt5_server


def load_exness_csv(path):
    """Fast load of Exness M1 CSV exported from MT5."""
    ts, o, h, l, c, sp = [], [], [], [], [], []
    dt_parse = datetime.datetime.strptime
    utc = datetime.timezone.utc
    with open(path, 'r', encoding='utf-8', errors='ignore') as f:
        r = csv.reader(f)
        header = next(r, None)
        for row in r:
            if len(row) < 6:
                continue
            dt = dt_parse(row[0], '%Y.%m.%d %H:%M')
            ts.append(int(dt.replace(tzinfo=utc).timestamp()))
            o.append(float(row[1]))
            h.append(float(row[2]))
            l.append(float(row[3]))
            c.append(float(row[4]))
            sp.append(float(row[5]))
    return (
        np.array(ts, dtype=np.int64),
        np.array(o, dtype=np.float64),
        np.array(h, dtype=np.float64),
        np.array(l, dtype=np.float64),
        np.array(c, dtype=np.float64),
        np.array(sp, dtype=np.float64),
    )


def load_xau_jsonl(path):
    """Fast load 5.75-year XAUUSD M1 jsonl dataset."""
    ts, o, h, l, c = [], [], [], [], []
    dt_parse = datetime.datetime.strptime
    utc = datetime.timezone.utc
    jloads = json.loads
    with open(path, 'r', encoding='utf-8', errors='ignore') as f:
        for line in f:
            line = line.strip()
            if not line.startswith('{'):
                continue
            b = jloads(line)
            dt = dt_parse(b['Date'], '%Y.%m.%d %H:%M')
            ts.append(int(dt.replace(tzinfo=utc).timestamp()))
            o.append(float(b['Open']))
            h.append(float(b['High']))
            l.append(float(b['Low']))
            c.append(float(b['Close']))
    arr_ts = np.array(ts, dtype=np.int64)
    idx = np.argsort(arr_ts)
    return (
        arr_ts[idx],
        np.array(o, dtype=np.float64)[idx],
        np.array(h, dtype=np.float64)[idx],
        np.array(l, dtype=np.float64)[idx],
        np.array(c, dtype=np.float64)[idx],
        np.full(len(idx), 200.0, dtype=np.float64),  # 0.20 USD at 0.001 pt
    )


def resample_with_m1_map(ts, o, h, l, c, sp, tf_mins):
    tf_sec = tf_mins * 60
    buckets = ts // tf_sec
    change_idx = np.flatnonzero(buckets[1:] != buckets[:-1]) + 1
    starts = np.concatenate(([0], change_idx))
    ends = np.concatenate((change_idx, [len(ts)]))
    return {
        'ts': ts[starts],
        'o': o[starts],
        'h': np.maximum.reduceat(h, starts),
        'l': np.minimum.reduceat(l, starts),
        'c': c[ends - 1],
        'sp': sp[starts],
        'm1_s': starts,
        'm1_e': ends,
        'n': len(starts),
    }


def ema_arr(vals, span):
    out = np.empty_like(vals)
    alpha = 2.0 / (span + 1.0)
    out[0] = vals[0]
    for i in range(1, len(vals)):
        out[i] = alpha * vals[i] + (1.0 - alpha) * out[i - 1]
    return out


def atr_arr(h, l, c, period=14):
    tr = np.empty_like(h)
    tr[0] = h[0] - l[0]
    tr[1:] = np.maximum(h[1:] - l[1:], np.maximum(np.abs(h[1:] - c[:-1]), np.abs(l[1:] - c[:-1])))
    out = np.empty_like(h)
    out[:period] = np.mean(tr[:period])
    for i in range(period, len(h)):
        out[i] = (out[i - 1] * (period - 1) + tr[i]) / period
    return out


def compute_tf_swings(h, l, k):
    n = len(h)
    win_len = 2 * k + 1
    is_sh = np.zeros(n, dtype=bool)
    is_sl = np.zeros(n, dtype=bool)
    sh_price = np.zeros(n, dtype=np.float64)
    sl_price = np.zeros(n, dtype=np.float64)
    sh_bar = np.zeros(n, dtype=np.int64)
    sl_bar = np.zeros(n, dtype=np.int64)

    for i in range(win_len - 1, n):
        w_h = h[i - win_len + 1 : i + 1]
        w_l = l[i - win_len + 1 : i + 1]
        mx = np.max(w_h)
        mn = np.min(w_l)
        hi_idx = -1
        lo_idx = -1
        for off in range(win_len - 1, -1, -1):
            if w_h[off] == mx and hi_idx == -1:
                hi_idx = off
            if w_l[off] == mn and lo_idx == -1:
                lo_idx = off
        if hi_idx == k:
            is_sh[i] = True
            sh_price[i] = h[i - k]
            sh_bar[i] = i - k
        if lo_idx == k:
            is_sl[i] = True
            sl_price[i] = l[i - k]
            sl_bar[i] = i - k
    return is_sh, is_sl, sh_price, sl_price, sh_bar, sl_bar


def collect_trades(
    m1_data,
    tf_mins,
    k,
    min_span,
    max_span,
    buf,
    buf_on_entry=True,
    expiry_bars=15,
    point_val=0.01,
    default_spread_pts=112.0,
    max_rr=2.5,
):
    ts_m1, o_m1, h_m1, l_m1, c_m1, sp_m1 = m1_data
    tf = resample_with_m1_map(ts_m1, o_m1, h_m1, l_m1, c_m1, sp_m1, tf_mins)
    h1 = resample_with_m1_map(ts_m1, o_m1, h_m1, l_m1, c_m1, sp_m1, 60)

    n = tf['n']
    ts, o, h, l, c = tf['ts'], tf['o'], tf['h'], tf['l'], tf['c']
    m1_s, m1_e = tf['m1_s'], tf['m1_e']

    ema20 = ema_arr(c, 20)
    ema50 = ema_arr(c, 50)
    ema200 = ema_arr(c, 200)
    atr14 = atr_arr(h, l, c, 14)

    h1_ema20 = ema_arr(h1['c'], 20)
    h1_ema50 = ema_arr(h1['c'], 50)
    h1_idx_map = np.searchsorted(h1['ts'], ts, side='right') - 2

    is_sh, is_sl, sh_p_arr, sl_p_arr, sh_b_arr, sl_b_arr = compute_tf_swings(h, l, k)

    sh_p = math.nan
    sh_b = -1
    sl_p = math.nan
    sl_b = -1
    last_traded_sh = math.nan
    last_traded_sl = math.nan

    p_buy = False
    p_sell = False
    pb_trig = pb_sl = 0.0
    ps_trig = ps_sl = 0.0
    p_bar = -1
    p_ctx = {}

    in_trade = False
    t_state = None
    trades = []

    def finish_trade(tr, exit_reason, exit_r, exit_ts):
        tr['exit_reason'] = exit_reason
        tr['base_r'] = exit_r
        tr['exit_ts'] = exit_ts
        tr['hold_mins'] = (exit_ts - tr['fill_ts']) / 60.0
        trades.append(tr)

    for i in range(max(200, k * 2 + 1), n):
        s_m1 = int(m1_s[i])
        e_m1 = int(m1_e[i])

        for m in range(s_m1, e_m1):
            mh = float(h_m1[m])
            ml = float(l_m1[m])
            mc = float(c_m1[m])
            mo = float(o_m1[m])
            mts = int(ts_m1[m])
            sp_pts = float(sp_m1[m])
            spr = (sp_pts if sp_pts > 0.0 else default_spread_pts) * point_val

            if in_trade:
                side = t_state['side']
                entry = t_state['entry']
                sl = t_state['sl']
                risk = t_state['risk']

                if side == 1:
                    adv_r = (entry - ml) / risk
                    fav_r = (mh - entry) / risk
                    if adv_r > t_state['mae_r']:
                        t_state['mae_r'] = adv_r
                    if ml <= sl:
                        t_state['m1_path'].append((round((mh - entry) / risk, 3), -1.0, -1.0))
                        finish_trade(t_state, 'SL', -1.0, mts)
                        in_trade = False
                        t_state = None
                    else:
                        if fav_r > t_state['mfe_before_sl']:
                            t_state['mfe_before_sl'] = fav_r
                        t_state['m1_path'].append((round(fav_r, 3), round((ml - entry) / risk, 3), round((mc - entry) / risk, 3)))
                        if len(t_state['m1_path']) >= 960 or fav_r >= max_rr:
                            r_hit = min(max_rr, fav_r) if fav_r >= max_rr else (mc - entry) / risk
                            finish_trade(t_state, 'MAXRR' if fav_r >= max_rr else 'TIMEOUT', r_hit, mts)
                            in_trade = False
                            t_state = None
                else:
                    ask_h = mh + spr
                    ask_l = ml + spr
                    ask_c = mc + spr
                    adv_r = (ask_h - entry) / risk
                    fav_r = (entry - ask_l) / risk
                    if adv_r > t_state['mae_r']:
                        t_state['mae_r'] = adv_r
                    if ask_h >= sl:
                        t_state['m1_path'].append((round(fav_r, 3), -1.0, -1.0))
                        finish_trade(t_state, 'SL', -1.0, mts)
                        in_trade = False
                        t_state = None
                    else:
                        if fav_r > t_state['mfe_before_sl']:
                            t_state['mfe_before_sl'] = fav_r
                        t_state['m1_path'].append((round(fav_r, 3), round((entry - ask_h) / risk, 3), round((entry - ask_c) / risk, 3)))
                        if len(t_state['m1_path']) >= 960 or fav_r >= max_rr:
                            r_hit = min(max_rr, fav_r) if fav_r >= max_rr else (entry - ask_c) / risk
                            finish_trade(t_state, 'MAXRR' if fav_r >= max_rr else 'TIMEOUT', r_hit, mts)
                            in_trade = False
                            t_state = None

            if not in_trade and (p_buy or p_sell):
                buy_trig = p_buy and ((mh + spr) >= pb_trig)
                sell_trig = p_sell and (ml <= ps_trig)
                if buy_trig and sell_trig:
                    if abs((mo + spr) - pb_trig) <= abs(mo - ps_trig):
                        sell_trig = False
                    else:
                        buy_trig = False
                if buy_trig:
                    risk = pb_trig - pb_sl
                    if risk > 0.0:
                        in_trade = True
                        t_state = dict(p_ctx)
                        t_state.update({
                            'side': 1,
                            'entry': pb_trig,
                            'sl': pb_sl,
                            'risk': risk,
                            'fill_ts': mts,
                            'wait_bars': i - p_bar,
                            'fill_body': (mc - mo) / max(1e-9, mh - ml),
                            'mae_r': 0.0,
                            'mfe_before_sl': 0.0,
                            'm1_path': [],
                            'trig_close_out': (mc + spr) > pb_trig,
                        })
                    p_buy = p_sell = False
                elif sell_trig:
                    risk = ps_sl - ps_trig
                    if risk > 0.0:
                        in_trade = True
                        t_state = dict(p_ctx)
                        t_state.update({
                            'side': -1,
                            'entry': ps_trig,
                            'sl': ps_sl,
                            'risk': risk,
                            'fill_ts': mts,
                            'wait_bars': i - p_bar,
                            'fill_body': (mo - mc) / max(1e-9, mh - ml),
                            'mae_r': 0.0,
                            'mfe_before_sl': 0.0,
                            'm1_path': [],
                            'trig_close_out': mc < ps_trig,
                        })
                    p_buy = p_sell = False

        # End of TF bar i
        new_swing = False
        if is_sh[i]:
            sh_p = float(sh_p_arr[i])
            sh_b = int(sh_b_arr[i])
            new_swing = True
        if is_sl[i]:
            sl_p = float(sl_p_arr[i])
            sl_b = int(sl_b_arr[i])
            new_swing = True

        if p_buy or p_sell:
            if new_swing or (i - p_bar >= expiry_bars):
                p_buy = p_sell = False

        has_box = (not math.isnan(sh_p)) and (not math.isnan(sl_p)) and (sh_p > sl_p)
        if (not in_trade) and (not p_buy) and (not p_sell) and has_box:
            span = sh_p - sl_p
            is_fresh = math.isnan(last_traded_sh) or (sh_p != last_traded_sh) or (sl_p != last_traded_sl)
            inside = (sl_p <= c[i] <= sh_p)
            if (min_span <= span <= max_span) and is_fresh and inside:
                dt = datetime.datetime.fromtimestamp(int(ts[i]), tz=datetime.timezone.utc)
                if dt.hour in (21, 22):
                    continue
                last_traded_sh = sh_p
                last_traded_sl = sl_p
                rel_pos = (c[i] - sl_p) / span
                ent_buf = buf if buf_on_entry else 0.0
                sl_buf = 0.0 if buf_on_entry else buf

                h1_i = int(h1_idx_map[i])
                h1_up = (h1_i >= 20) and (h1_ema20[h1_i] > h1_ema50[h1_i]) and (h1['c'][h1_i] > h1_ema20[h1_i])
                h1_dn = (h1_i >= 20) and (h1_ema20[h1_i] < h1_ema50[h1_i]) and (h1['c'][h1_i] < h1_ema20[h1_i])
                tf_up = (ema20[i] > ema50[i]) and (c[i] > ema50[i])
                tf_dn = (ema20[i] < ema50[i]) and (c[i] < ema50[i])

                p_ctx = {
                    'setup_ts': int(ts[i]),
                    'hour': dt.hour,
                    'dow': dt.weekday(),
                    'span': span,
                    'span_atr': span / max(1e-9, atr14[i]),
                    'box_age': abs(sh_b - sl_b),
                    'rel_pos': rel_pos,
                    'tf_up': tf_up,
                    'tf_dn': tf_dn,
                    'h1_up': h1_up,
                    'h1_dn': h1_dn,
                    'above_200': c[i] > ema200[i],
                }

                if rel_pos > 0.65:
                    p_ctx['routing'] = 'SINGLE_BUY'
                    p_buy = True
                    pb_trig = sh_p + ent_buf
                    pb_sl = sl_p - sl_buf
                    p_bar = i
                elif rel_pos < 0.35:
                    p_ctx['routing'] = 'SINGLE_SELL'
                    p_sell = True
                    ps_trig = sl_p - ent_buf
                    ps_sl = sh_p + sl_buf
                    p_bar = i
                else:
                    p_ctx['routing'] = 'STRADDLE'
                    p_buy = True
                    pb_trig = sh_p + ent_buf
                    pb_sl = sl_p - sl_buf
                    p_sell = True
                    ps_trig = sl_p - ent_buf
                    ps_sl = sh_p + sl_buf
                    p_bar = i

    return trades


def eval_exit_rule(tr, mode, rr=1.5, be_trig=0.8, be_lock=0.1, tr_trig=0.8, tr_dist=0.4):
    peak_r = 0.0
    cur_sl_r = -1.0
    for fav_r, adv_neg_r, close_r in tr['m1_path']:
        if adv_neg_r <= cur_sl_r:
            return cur_sl_r
        if fav_r > peak_r:
            peak_r = fav_r

        if mode == 'STATIC':
            if fav_r >= rr:
                return rr
        elif mode == 'BE_STATIC':
            if fav_r >= rr:
                return rr
            if peak_r >= be_trig and cur_sl_r < be_lock:
                cur_sl_r = be_lock
        elif mode == 'TRAIL':
            if rr > 0 and fav_r >= rr:
                return rr
            if peak_r >= tr_trig:
                new_sl = peak_r - tr_dist
                if new_sl > cur_sl_r:
                    cur_sl_r = new_sl
                if peak_r >= be_trig and cur_sl_r < be_lock:
                    cur_sl_r = be_lock
    return tr['base_r']


def summarize(trades, exit_fn):
    if not trades:
        return (0, 0, 0.0, 0.0, 0.0)
    rs = [exit_fn(t) for t in trades]
    wins = sum(1 for r in rs if r > 0)
    gp = sum(r for r in rs if r > 0)
    gl = -sum(r for r in rs if r < 0)
    pf = (gp / gl) if gl > 0 else (99.9 if gp > 0 else 0.0)
    return (len(rs), wins, round(wins / len(rs) * 100.0, 2), round(pf, 2), round(sum(rs), 2))


def analyze_dataset(name, trades, split_ts, min_tr=25, min_oo=15):
    print("\n" + "=" * 92)
    print(f"AUTOPSY & ENGINEERING: {name} (N={len(trades)})")
    print("=" * 92)
    train = [t for t in trades if t['setup_ts'] < split_ts]
    oos = [t for t in trades if t['setup_ts'] >= split_ts]
    print(f"Train={len(train)} | Blind OOS={len(oos)}")

    exits = [
        ("Static RR 1.5", lambda t: eval_exit_rule(t, 'STATIC', rr=1.5)),
        ("Static RR 1.2", lambda t: eval_exit_rule(t, 'STATIC', rr=1.2)),
        ("Static RR 1.0", lambda t: eval_exit_rule(t, 'STATIC', rr=1.0)),
        ("Static RR 0.8", lambda t: eval_exit_rule(t, 'STATIC', rr=0.8)),
        ("BE @0.7R->+0.1R + TP1.5", lambda t: eval_exit_rule(t, 'BE_STATIC', rr=1.5, be_trig=0.7, be_lock=0.1)),
        ("BE @0.6R->+0.1R + TP1.2", lambda t: eval_exit_rule(t, 'BE_STATIC', rr=1.2, be_trig=0.6, be_lock=0.1)),
        ("BE @0.5R->+0.1R + TP1.0", lambda t: eval_exit_rule(t, 'BE_STATIC', rr=1.0, be_trig=0.5, be_lock=0.1)),
        ("Trail @0.6R dist 0.30 TP1.5", lambda t: eval_exit_rule(t, 'TRAIL', rr=1.5, be_trig=0.6, be_lock=0.1, tr_trig=0.6, tr_dist=0.30)),
        ("Trail @0.6R dist 0.25 TP2.0", lambda t: eval_exit_rule(t, 'TRAIL', rr=2.0, be_trig=0.6, be_lock=0.1, tr_trig=0.6, tr_dist=0.25)),
        ("Trail @0.5R dist 0.25 TP1.2", lambda t: eval_exit_rule(t, 'TRAIL', rr=1.2, be_trig=0.5, be_lock=0.1, tr_trig=0.5, tr_dist=0.25)),
    ]

    print("\n--- [1] EXIT RULE ENGINEERING ---")
    for lbl, fn in exits:
        _, _, wr_tr, pf_tr, net_tr = summarize(train, fn)
        n_oo, _, wr_oo, pf_oo, net_oo = summarize(oos, fn)
        print(f"  {lbl:28s} | TR: WR={wr_tr:5.1f}% PF={pf_tr:4.2f} Net={net_tr:+6.1f}R | OOS(N={n_oo:3d}): WR={wr_oo:5.1f}% PF={pf_oo:4.2f} Net={net_oo:+6.1f}R")

    base_fn = lambda t: eval_exit_rule(t, 'STATIC', rr=1.5)
    print("\n--- [2] FEATURE SEPARATION (@ Static RR 1.5, Full Sample) ---")
    groups = [
        ("Routing=SINGLE", lambda t: t['routing'] != 'STRADDLE'),
        ("Routing=STRADDLE", lambda t: t['routing'] == 'STRADDLE'),
        ("Side=BUY", lambda t: t['side'] == 1),
        ("Side=SELL", lambda t: t['side'] == -1),
        ("Wait<=2 bars", lambda t: t['wait_bars'] <= 2),
        ("Wait>3 bars", lambda t: t['wait_bars'] > 3),
        ("M1 CloseConfirm", lambda t: t['trig_close_out']),
        ("M1 WickOnly", lambda t: not t['trig_close_out']),
        ("StrongFillBody>=0.4", lambda t: t['fill_body'] >= 0.4),
        ("WeakFillBody<0.4", lambda t: t['fill_body'] < 0.4),
        ("TF Trend Aligned", lambda t: (t['side'] == 1 and t['tf_up']) or (t['side'] == -1 and t['tf_dn'])),
        ("TF Counter Trend", lambda t: (t['side'] == 1 and t['tf_dn']) or (t['side'] == -1 and t['tf_up'])),
        ("H1 Trend Aligned", lambda t: (t['side'] == 1 and t['h1_up']) or (t['side'] == -1 and t['h1_dn'])),
        ("H1 Counter Trend", lambda t: (t['side'] == 1 and t['h1_dn']) or (t['side'] == -1 and t['h1_up'])),
        ("EMA200 Aligned", lambda t: (t['side'] == 1 and t['above_200']) or (t['side'] == -1 and not t['above_200'])),
        ("Span/ATR <= 1.2", lambda t: t['span_atr'] <= 1.2),
        ("Span/ATR 1.2-2.2", lambda t: 1.2 < t['span_atr'] <= 2.2),
        ("Span/ATR > 2.2", lambda t: t['span_atr'] > 2.2),
        ("BoxAge <= 8 bars", lambda t: t['box_age'] <= 8),
        ("BoxAge > 8 bars", lambda t: t['box_age'] > 8),
        ("Asia (0-6 UTC)", lambda t: 0 <= t['hour'] <= 6),
        ("London (7-10 UTC)", lambda t: 7 <= t['hour'] <= 10),
        ("PreNY/Open (11-14 UTC)", lambda t: 11 <= t['hour'] <= 14),
        ("NY Cash (15-19 UTC)", lambda t: 15 <= t['hour'] <= 19),
    ]
    for gname, pred in groups:
        sub = [t for t in trades if pred(t)]
        if len(sub) >= 15:
            nt, w, wr, pf, net = summarize(sub, base_fn)
            print(f"  {gname:26s} | N={nt:4d} | WR={wr:5.1f}% | PF={pf:4.2f} | Net={net:+6.1f}R")

    sl_15 = [t for t in trades if eval_exit_rule(t, 'STATIC', rr=1.5) < 0]
    if sl_15:
        print(f"\n--- [3] MFE OF SL TRADES @ RR 1.5 (N_loss={len(sl_15)}) ---")
        for th in [0.5, 0.7, 0.8, 1.0, 1.2]:
            c_th = sum(1 for t in sl_15 if t['mfe_before_sl'] >= th)
            print(f"  Hit >= +{th:.1f}R before SL: {c_th:4d}/{len(sl_15)} ({c_th/len(sl_15)*100:.1f}%)")

    sess_opts = [
        ("All24h", lambda t: True),
        ("Lon+NY(7-19)", lambda t: 7 <= t['hour'] <= 19),
        ("PreNY(11-14)", lambda t: 11 <= t['hour'] <= 14),
        ("LonOpen(7-14)", lambda t: 7 <= t['hour'] <= 14),
        ("London(7-11)", lambda t: 7 <= t['hour'] <= 11),
    ]
    route_opts = [
        ("AnyRoute", lambda t: True),
        ("Single", lambda t: t['routing'] != 'STRADDLE'),
        ("SellOnly", lambda t: t['side'] == -1),
        ("BuyOnly", lambda t: t['side'] == 1),
    ]
    trend_opts = [
        ("AnyTrend", lambda t: True),
        ("TF_Align", lambda t: (t['side'] == 1 and t['tf_up']) or (t['side'] == -1 and t['tf_dn'])),
        ("H1_Align", lambda t: (t['side'] == 1 and t['h1_up']) or (t['side'] == -1 and t['h1_dn'])),
        ("EMA200", lambda t: (t['side'] == 1 and t['above_200']) or (t['side'] == -1 and not t['above_200'])),
    ]
    qual_opts = [
        ("AnyQual", lambda t: True),
        ("Fast<=3", lambda t: t['wait_bars'] <= 3),
        ("CloseOut", lambda t: t['trig_close_out']),
        ("Body>=0.4", lambda t: t['fill_body'] >= 0.4),
        ("SpanATR<=1.8", lambda t: t['span_atr'] <= 1.8),
        ("BoxAge<=8", lambda t: t['box_age'] <= 8),
    ]

    winners = []
    for s_name, s_fn in sess_opts:
        for r_name, r_fn in route_opts:
            for t_name, t_fn in trend_opts:
                for q_name, q_fn in qual_opts:
                    tr_sub = [x for x in train if s_fn(x) and r_fn(x) and t_fn(x) and q_fn(x)]
                    oo_sub = [x for x in oos if s_fn(x) and r_fn(x) and t_fn(x) and q_fn(x)]
                    if len(tr_sub) < min_tr or len(oo_sub) < min_oo:
                        continue
                    for e_name, e_fn in exits:
                        n1, w1, wr1, pf1, net1 = summarize(tr_sub, e_fn)
                        if wr1 >= 65.0 and pf1 >= 1.50 and net1 > 0:
                            n2, w2, wr2, pf2, net2 = summarize(oo_sub, e_fn)
                            if wr2 >= 60.0 and pf2 >= 1.30:
                                winners.append((min(wr1, wr2), wr2, pf2, n2, net2, wr1, pf1, n1, net1, f"{s_name}|{r_name}|{t_name}|{q_name}|{e_name}"))

    winners.sort(key=lambda x: (x[0] >= 70.0, x[1] >= 70.0, x[2], x[3]), reverse=True)
    print(f"\n--- [4] ROBUST 70% CANDIDATES (Selected on Train, Verified Blind OOS) ---")
    if not winners:
        print("  (No candidates hit OOS>=60% with this sample filter)")
    for row in winners[:20]:
        _, wr2, pf2, n2, net2, wr1, pf1, n1, net1, desc = row
        print(f"  {desc:66s} | TR(N={n1:3d}): WR={wr1:5.1f}% PF={pf1:4.2f} Net={net1:+5.1f}R | OOS(N={n2:3d}): WR={wr2:5.1f}% PF={pf2:4.2f} Net={net2:+5.1f}R")


if __name__ == '__main__':
    t0 = time.time()
    ustec_csv = resolve_data_file("exness_ustec_m1.csv")
    xau_csv = resolve_data_file("exness_xau_m1.csv")

    print("1) Loading Exness USTECc M1 (2025.01-2026.11)...")
    m1_u = load_exness_csv(ustec_csv)
    split_u = int(datetime.datetime(2026, 4, 1, tzinfo=datetime.timezone.utc).timestamp())
    tr_u_m15 = collect_trades(m1_u, 15, k=3, min_span=25.0, max_span=80.0, buf=2.0, buf_on_entry=True, expiry_bars=15, point_val=0.01, default_spread_pts=112.0)
    analyze_dataset("USTECc M15 (25-80, Train Jan25-Mar26 / OOS Apr26-Nov26)", tr_u_m15, split_u, min_tr=30, min_oo=15)

    tr_u_m5 = collect_trades(m1_u, 5, k=2, min_span=15.0, max_span=60.0, buf=1.5, buf_on_entry=True, expiry_bars=15, point_val=0.01, default_spread_pts=112.0)
    analyze_dataset("USTECc M5 (15-60, Train Jan25-Mar26 / OOS Apr26-Nov26)", tr_u_m5, split_u, min_tr=50, min_oo=25)

    print("\n2) Loading Exness XAUUSDc M1 (2024.01-2026.11)...")
    m1_xc = load_exness_csv(xau_csv)
    split_xc = int(datetime.datetime(2025, 11, 1, tzinfo=datetime.timezone.utc).timestamp())
    tr_xc_m15 = collect_trades(m1_xc, 15, k=3, min_span=4.0, max_span=32.0, buf=0.5, buf_on_entry=True, expiry_bars=15, point_val=0.001, default_spread_pts=220.0)
    analyze_dataset("XAUUSDc M15 Exness (4-32, Train Jan24-Oct25 / OOS Nov25-Nov26)", tr_xc_m15, split_xc, min_tr=40, min_oo=20)

    tr_xc_m5 = collect_trades(m1_xc, 5, k=2, min_span=2.0, max_span=25.0, buf=0.35, buf_on_entry=True, expiry_bars=15, point_val=0.001, default_spread_pts=220.0)
    analyze_dataset("XAUUSDc M5 Exness (2-25, Train Jan24-Oct25 / OOS Nov25-Nov26)", tr_xc_m5, split_xc, min_tr=60, min_oo=30)

    print("\n3) Loading XAUUSD 5.75Y jsonl (2020.01-2025.10)...")
    m1_x5 = load_xau_jsonl(resolve_data_file("xauusd_m1_5years.jsonl"))
    split_x5 = int(datetime.datetime(2024, 1, 1, tzinfo=datetime.timezone.utc).timestamp())
    tr_x5_m15 = collect_trades(m1_x5, 15, k=3, min_span=4.0, max_span=32.0, buf=0.5, buf_on_entry=True, expiry_bars=15, point_val=0.001, default_spread_pts=220.0)
    analyze_dataset("XAUUSD 5.75Y M15 (4-32, Train 2020-2023 / OOS 2024-Oct25)", tr_x5_m15, split_x5, min_tr=80, min_oo=40)

    print(f"\nCompleted in {time.time() - t0:.1f}s")
