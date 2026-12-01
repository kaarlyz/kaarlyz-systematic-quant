import datetime
import math
import time
import numpy as np
from paths import resolve_data_file, resolve_mt5_port_dir, resolve_wine_prefix, get_mt5_login, get_mt5_server
from discover_70wr import (
    load_exness_csv,
    load_xau_jsonl,
    resample_with_m1_map,
    ema_arr,
    atr_arr,
    compute_tf_swings,
    eval_exit_rule,
    summarize,
)


def simulate_true_close(
    m1_data,
    tf_mins,
    k,
    min_span,
    max_span,
    buf,
    entry_mode='M1_CLOSE',  # 'STOP', 'M1_CLOSE', 'M1_CLOSE_BODY'
    min_body=0.35,
    max_chase_frac=0.60,
    expiry_bars=15,
    point_val=0.01,
    default_spread_pts=112.0,
    buf_on_entry=True,
    use_atr_span=False,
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
    sl_p = math.nan
    last_traded_sh = math.nan
    last_traded_sl = math.nan

    p_buy = p_sell = False
    pb_trig = pb_sl = ps_trig = ps_sl = p_span = 0.0
    p_bar = -1
    p_ctx = {}

    in_trade = False
    t_state = None
    trades = []

    def finish_trade(tr, exit_r, exit_ts):
        tr['base_r'] = exit_r
        tr['exit_ts'] = exit_ts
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
                    fav_r = (mh - entry) / risk
                    if ml <= sl:
                        t_state['m1_path'].append((round(fav_r, 3), -1.0, -1.0))
                        finish_trade(t_state, -1.0, mts)
                        in_trade = False
                        t_state = None
                    else:
                        t_state['m1_path'].append((round(fav_r, 3), round((ml - entry) / risk, 3), round((mc - entry) / risk, 3)))
                        if len(t_state['m1_path']) >= 960 or fav_r >= max_rr:
                            finish_trade(t_state, min(max_rr, fav_r) if fav_r >= max_rr else (mc - entry) / risk, mts)
                            in_trade = False
                            t_state = None
                else:
                    ask_h = mh + spr
                    ask_l = ml + spr
                    ask_c = mc + spr
                    fav_r = (entry - ask_l) / risk
                    if ask_h >= sl:
                        t_state['m1_path'].append((round(fav_r, 3), -1.0, -1.0))
                        finish_trade(t_state, -1.0, mts)
                        in_trade = False
                        t_state = None
                    else:
                        t_state['m1_path'].append((round(fav_r, 3), round((entry - ask_h) / risk, 3), round((entry - ask_c) / risk, 3)))
                        if len(t_state['m1_path']) >= 960 or fav_r >= max_rr:
                            finish_trade(t_state, min(max_rr, fav_r) if fav_r >= max_rr else (entry - ask_c) / risk, mts)
                            in_trade = False
                            t_state = None

            if not in_trade and (p_buy or p_sell):
                rng_m1 = max(1e-9, mh - ml)
                if entry_mode == 'STOP':
                    b_hit = p_buy and ((mh + spr) >= pb_trig)
                    s_hit = p_sell and (ml <= ps_trig)
                    b_fill = pb_trig
                    s_fill = ps_trig
                else:
                    # Wait for ACTUAL M1 close beyond trigger, fill at M1 close (Ask for BUY, Bid for SELL)
                    b_ok = p_buy and ((mc + spr) > pb_trig) and ((mc - pb_trig) <= max_chase_frac * p_span)
                    s_ok = p_sell and (mc < ps_trig) and ((ps_trig - mc) <= max_chase_frac * p_span)
                    if entry_mode == 'M1_CLOSE_BODY':
                        b_ok = b_ok and (((mc - mo) / rng_m1) >= min_body)
                        s_ok = s_ok and (((mo - mc) / rng_m1) >= min_body)
                    b_hit = b_ok
                    s_hit = s_ok
                    b_fill = mc + spr
                    s_fill = mc

                if b_hit and s_hit:
                    s_hit = False
                if b_hit:
                    risk = b_fill - pb_sl
                    if risk > 0.0:
                        in_trade = True
                        t_state = dict(p_ctx)
                        t_state.update({'side': 1, 'entry': b_fill, 'sl': pb_sl, 'risk': risk, 'fill_ts': mts, 'm1_path': []})
                    p_buy = p_sell = False
                elif s_hit:
                    risk = ps_sl - s_fill
                    if risk > 0.0:
                        in_trade = True
                        t_state = dict(p_ctx)
                        t_state.update({'side': -1, 'entry': s_fill, 'sl': ps_sl, 'risk': risk, 'fill_ts': mts, 'm1_path': []})
                    p_buy = p_sell = False

        # End of TF bar i
        new_swing = False
        if is_sh[i]:
            sh_p = float(sh_p_arr[i])
            new_swing = True
        if is_sl[i]:
            sl_p = float(sl_p_arr[i])
            new_swing = True
        if p_buy or p_sell:
            if new_swing or (i - p_bar >= expiry_bars):
                p_buy = p_sell = False

        has_box = (not math.isnan(sh_p)) and (not math.isnan(sl_p)) and (sh_p > sl_p)
        if (not in_trade) and (not p_buy) and (not p_sell) and has_box:
            span = sh_p - sl_p
            lo_sp = (atr14[i] * 0.8) if use_atr_span else min_span
            hi_sp = (atr14[i] * 3.0) if use_atr_span else max_span
            cur_buf = (atr14[i] * 0.12) if use_atr_span else buf
            is_fresh = math.isnan(last_traded_sh) or (sh_p != last_traded_sh) or (sl_p != last_traded_sl)
            inside = (sl_p <= c[i] <= sh_p)
            if (lo_sp <= span <= hi_sp) and is_fresh and inside:
                dt = datetime.datetime.fromtimestamp(int(ts[i]), tz=datetime.timezone.utc)
                if dt.hour in (21, 22):
                    continue
                last_traded_sh = sh_p
                last_traded_sl = sl_p
                rel_pos = (c[i] - sl_p) / span
                ent_buf = cur_buf if buf_on_entry else 0.0
                sl_buf = 0.0 if buf_on_entry else cur_buf

                h1_i = int(h1_idx_map[i])
                h1_up = (h1_i >= 20) and (h1_ema20[h1_i] > h1_ema50[h1_i]) and (h1['c'][h1_i] > h1_ema20[h1_i])
                h1_dn = (h1_i >= 20) and (h1_ema20[h1_i] < h1_ema50[h1_i]) and (h1['c'][h1_i] < h1_ema20[h1_i])
                tf_up = (ema20[i] > ema50[i]) and (c[i] > ema50[i])
                tf_dn = (ema20[i] < ema50[i]) and (c[i] < ema50[i])

                p_ctx = {
                    'setup_ts': int(ts[i]),
                    'hour': dt.hour,
                    'tf_up': tf_up,
                    'tf_dn': tf_dn,
                    'h1_up': h1_up,
                    'h1_dn': h1_dn,
                    'above_200': c[i] > ema200[i],
                }
                p_span = span
                if rel_pos > 0.65:
                    p_ctx['routing'] = 'SINGLE'
                    p_buy = True; pb_trig = sh_p + ent_buf; pb_sl = sl_p - sl_buf; p_bar = i
                elif rel_pos < 0.35:
                    p_ctx['routing'] = 'SINGLE'
                    p_sell = True; ps_trig = sl_p - ent_buf; ps_sl = sh_p + sl_buf; p_bar = i
                else:
                    p_ctx['routing'] = 'STRADDLE'
                    p_buy = True; pb_trig = sh_p + ent_buf; pb_sl = sl_p - sl_buf
                    p_sell = True; ps_trig = sl_p - ent_buf; ps_sl = sh_p + sl_buf; p_bar = i

    return trades


def run_suite(label, m1_data, tf_mins, k, min_sp, max_sp, buf, pt, def_sp, split_ts, use_atr=False):
    print(f"\n=== {label} ===")
    for emode in ['STOP', 'M1_CLOSE', 'M1_CLOSE_BODY']:
        trs = simulate_true_close(m1_data, tf_mins, k, min_sp, max_sp, buf, entry_mode=emode, point_val=pt, default_spread_pts=def_sp, use_atr_span=use_atr)
        train = [t for t in trs if t['setup_ts'] < split_ts]
        oos = [t for t in trs if t['setup_ts'] >= split_ts]
        print(f"  [Entry={emode}] All N={len(trs)} (TR={len(train)}, OOS={len(oos)})")
        exits = [
            ("Static 1.5", lambda t: eval_exit_rule(t, 'STATIC', rr=1.5)),
            ("Static 1.2", lambda t: eval_exit_rule(t, 'STATIC', rr=1.2)),
            ("BE 0.6->0.1 TP1.2", lambda t: eval_exit_rule(t, 'BE_STATIC', rr=1.2, be_trig=0.6, be_lock=0.1)),
            ("Trail 0.5/0.25 TP1.2", lambda t: eval_exit_rule(t, 'TRAIL', rr=1.2, be_trig=0.5, be_lock=0.1, tr_trig=0.5, tr_dist=0.25)),
            ("Trail 0.6/0.25 TP1.5", lambda t: eval_exit_rule(t, 'TRAIL', rr=1.5, be_trig=0.6, be_lock=0.1, tr_trig=0.6, tr_dist=0.25)),
        ]
        # All 24h vs PreNY(11-14) vs London(7-11) vs H1_Align / EMA200
        filts = [
            ("All24h", lambda t: True),
            ("PreNY(11-14)", lambda t: 11 <= t['hour'] <= 14),
            ("LonOpen(7-14)", lambda t: 7 <= t['hour'] <= 14),
            ("LonOpen+H1", lambda t: (7 <= t['hour'] <= 14) and ((t['side'] == 1 and t['h1_up']) or (t['side'] == -1 and t['h1_dn']))),
            ("Lon(7-11)+EMA200", lambda t: (7 <= t['hour'] <= 11) and ((t['side'] == 1 and t['above_200']) or (t['side'] == -1 and not t['above_200']))),
        ]
        for fname, fpred in filts:
            tr_f = [t for t in train if fpred(t)]
            oo_f = [t for t in oos if fpred(t)]
            if len(oo_f) < 12:
                continue
            for ename, efn in exits:
                _, _, wr1, pf1, net1 = summarize(tr_f, efn)
                n2, _, wr2, pf2, net2 = summarize(oo_f, efn)
                if wr1 >= 65.0 and wr2 >= 65.0 and pf1 >= 1.25 and pf2 >= 1.25:
                    print(f"    {fname:16s} | {ename:20s} | TR(N={len(tr_f):3d}) WR={wr1:5.1f}% PF={pf1:4.2f} Net={net1:+5.1f}R | OOS(N={n2:3d}) WR={wr2:5.1f}% PF={pf2:4.2f} Net={net2:+5.1f}R")


if __name__ == '__main__':
    t0 = time.time()
    m1_u = load_exness_csv(resolve_data_file("exness_ustec_m1.csv"))
    split_u = int(datetime.datetime(2026, 4, 1, tzinfo=datetime.timezone.utc).timestamp())
    run_suite("USTECc M15 (25-80, buf=2.0)", m1_u, 15, 3, 25.0, 80.0, 2.0, 0.01, 112.0, split_u)
    run_suite("USTECc M5 (15-60, buf=1.5)", m1_u, 5, 2, 15.0, 60.0, 1.5, 0.01, 112.0, split_u)

    m1_xc = load_exness_csv(resolve_data_file("exness_xau_m1.csv"))
    split_xc = int(datetime.datetime(2025, 11, 1, tzinfo=datetime.timezone.utc).timestamp())
    run_suite("XAUUSDc M15 (4-32, buf=0.5)", m1_xc, 15, 3, 4.0, 32.0, 0.5, 0.001, 220.0, split_xc)
    run_suite("XAUUSDc M5 (2-25, buf=0.35)", m1_xc, 5, 2, 2.0, 25.0, 0.35, 0.001, 220.0, split_xc)

    m1_x5 = load_xau_jsonl(resolve_data_file("xauusd_m1_5years.jsonl"))
    split_x5 = int(datetime.datetime(2024, 1, 1, tzinfo=datetime.timezone.utc).timestamp())
    run_suite("XAUUSD 5.75Y M15 (ATR Span 0.8-3.0)", m1_x5, 15, 3, 4.0, 32.0, 0.5, 0.001, 220.0, split_x5, use_atr=True)
    print(f"\nDone in {time.time() - t0:.1f}s")
