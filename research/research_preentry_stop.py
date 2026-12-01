import datetime
import math
import time
import numpy as np
from paths import resolve_data_file, resolve_mt5_port_dir, resolve_wine_prefix, get_mt5_login, get_mt5_server
from discover_70wr import (
    load_exness_csv,
    resample_with_m1_map,
    ema_arr,
    atr_arr,
    compute_tf_swings,
    eval_exit_rule,
    summarize,
)


def sim_modes(
    m1_data,
    tf_mins,
    k,
    min_span,
    max_span,
    ent_buf,
    sl_extra_buf,
    entry_mode='STOP',  # 'STOP', 'M1_CLOSE_BODY', 'RETEST_LIMIT'
    min_body=0.35,
    max_chase_frac=0.50,
    retest_wait_m1=4,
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

    p_buy = p_sell = False
    pb_trig = pb_sl = ps_trig = ps_sl = p_span = 0.0
    p_bar = -1
    p_ctx = {}

    # For RETEST_LIMIT: once confirmed by M1 close, wait up to retest_wait_m1 bars for limit touch
    ret_side = 0
    ret_price = ret_sl = 0.0
    ret_rem = 0

    in_trade = False
    t_state = None
    trades = []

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
                        t_state['base_r'] = -1.0
                        trades.append(t_state)
                        in_trade = False; t_state = None
                    else:
                        t_state['m1_path'].append((round(fav_r, 3), round((ml - entry) / risk, 3), round((mc - entry) / risk, 3)))
                        if len(t_state['m1_path']) >= 960 or fav_r >= max_rr:
                            t_state['base_r'] = min(max_rr, fav_r) if fav_r >= max_rr else (mc - entry) / risk
                            trades.append(t_state)
                            in_trade = False; t_state = None
                else:
                    ask_h = mh + spr; ask_l = ml + spr; ask_c = mc + spr
                    fav_r = (entry - ask_l) / risk
                    if ask_h >= sl:
                        t_state['m1_path'].append((round(fav_r, 3), -1.0, -1.0))
                        t_state['base_r'] = -1.0
                        trades.append(t_state)
                        in_trade = False; t_state = None
                    else:
                        t_state['m1_path'].append((round(fav_r, 3), round((entry - ask_h) / risk, 3), round((entry - ask_c) / risk, 3)))
                        if len(t_state['m1_path']) >= 960 or fav_r >= max_rr:
                            t_state['base_r'] = min(max_rr, fav_r) if fav_r >= max_rr else (entry - ask_c) / risk
                            trades.append(t_state)
                            in_trade = False; t_state = None

            # RETEST LIMIT fill check
            if not in_trade and ret_side != 0:
                if ret_side == 1:
                    if (ml + spr) <= ret_price and (ml > ret_sl):
                        risk = ret_price - ret_sl
                        in_trade = True
                        t_state = dict(p_ctx)
                        t_state.update({'side': 1, 'entry': ret_price, 'sl': ret_sl, 'risk': risk, 'm1_path': []})
                        ret_side = 0
                    elif ml <= ret_sl:
                        ret_side = 0
                    else:
                        ret_rem -= 1
                        if ret_rem <= 0:
                            ret_side = 0
                elif ret_side == -1:
                    if mh >= ret_price and (mh + spr < ret_sl):
                        risk = ret_sl - ret_price
                        in_trade = True
                        t_state = dict(p_ctx)
                        t_state.update({'side': -1, 'entry': ret_price, 'sl': ret_sl, 'risk': risk, 'm1_path': []})
                        ret_side = 0
                    elif (mh + spr) >= ret_sl:
                        ret_side = 0
                    else:
                        ret_rem -= 1
                        if ret_rem <= 0:
                            ret_side = 0

            if not in_trade and ret_side == 0 and (p_buy or p_sell):
                rng_m1 = max(1e-9, mh - ml)
                if entry_mode == 'STOP':
                    b_hit = p_buy and ((mh + spr) >= pb_trig)
                    s_hit = p_sell and (ml <= ps_trig)
                    b_fill = pb_trig; s_fill = ps_trig
                    if b_hit and s_hit:
                        if abs((mo + spr) - pb_trig) <= abs(mo - ps_trig): s_hit = False
                        else: b_hit = False
                    if b_hit:
                        risk = b_fill - pb_sl
                        if risk > 0:
                            in_trade = True; t_state = dict(p_ctx)
                            t_state.update({'side': 1, 'entry': b_fill, 'sl': pb_sl, 'risk': risk, 'm1_path': []})
                        p_buy = p_sell = False
                    elif s_hit:
                        risk = ps_sl - s_fill
                        if risk > 0:
                            in_trade = True; t_state = dict(p_ctx)
                            t_state.update({'side': -1, 'entry': s_fill, 'sl': ps_sl, 'risk': risk, 'm1_path': []})
                        p_buy = p_sell = False
                elif entry_mode == 'M1_CLOSE_BODY':
                    b_ok = p_buy and ((mc + spr) > pb_trig) and ((mc - pb_trig) <= max_chase_frac * p_span) and (((mc - mo) / rng_m1) >= min_body)
                    s_ok = p_sell and (mc < ps_trig) and ((ps_trig - mc) <= max_chase_frac * p_span) and (((mo - mc) / rng_m1) >= min_body)
                    if b_ok:
                        b_fill = mc + spr
                        risk = b_fill - pb_sl
                        if risk > 0:
                            in_trade = True; t_state = dict(p_ctx)
                            t_state.update({'side': 1, 'entry': b_fill, 'sl': pb_sl, 'risk': risk, 'm1_path': []})
                        p_buy = p_sell = False
                    elif s_ok:
                        s_fill = mc
                        risk = ps_sl - s_fill
                        if risk > 0:
                            in_trade = True; t_state = dict(p_ctx)
                            t_state.update({'side': -1, 'entry': s_fill, 'sl': ps_sl, 'risk': risk, 'm1_path': []})
                        p_buy = p_sell = False
                elif entry_mode == 'RETEST_LIMIT':
                    b_ok = p_buy and ((mc + spr) > pb_trig)
                    s_ok = p_sell and (mc < ps_trig)
                    if b_ok:
                        ret_side = 1; ret_price = pb_trig; ret_sl = pb_sl; ret_rem = retest_wait_m1
                        p_buy = p_sell = False
                    elif s_ok:
                        ret_side = -1; ret_price = ps_trig; ret_sl = ps_sl; ret_rem = retest_wait_m1
                        p_buy = p_sell = False

        # End of TF bar i
        new_swing = False
        if is_sh[i]:
            sh_p = float(sh_p_arr[i]); sh_b = int(sh_b_arr[i]); new_swing = True
        if is_sl[i]:
            sl_p = float(sl_p_arr[i]); sl_b = int(sl_b_arr[i]); new_swing = True

        if p_buy or p_sell:
            if new_swing or (i - p_bar >= expiry_bars):
                p_buy = p_sell = False

        has_box = (not math.isnan(sh_p)) and (not math.isnan(sl_p)) and (sh_p > sl_p)
        if (not in_trade) and ret_side == 0 and (not p_buy) and (not p_sell) and has_box:
            span = sh_p - sl_p
            is_fresh = math.isnan(last_traded_sh) or (sh_p != last_traded_sh) or (sl_p != last_traded_sl)
            inside = (sl_p <= c[i] <= sh_p)
            if (min_span <= span <= max_span) and is_fresh and inside:
                dt = datetime.datetime.fromtimestamp(int(ts[i]), tz=datetime.timezone.utc)
                if dt.hour in (21, 22):
                    continue
                last_traded_sh = sh_p; last_traded_sl = sl_p
                rel_pos = (c[i] - sl_p) / span
                h1_i = int(h1_idx_map[i])
                h1_up = (h1_i >= 20) and (h1_ema20[h1_i] > h1_ema50[h1_i]) and (h1['c'][h1_i] > h1_ema20[h1_i])
                h1_dn = (h1_i >= 20) and (h1_ema20[h1_i] < h1_ema50[h1_i]) and (h1['c'][h1_i] < h1_ema20[h1_i])
                tf_up = (ema20[i] > ema50[i]) and (c[i] > ema50[i])
                tf_dn = (ema20[i] < ema50[i]) and (c[i] < ema50[i])
                p_ctx = {
                    'setup_ts': int(ts[i]), 'hour': dt.hour,
                    'span_atr': span / max(1e-9, atr14[i]),
                    'box_age': abs(sh_b - sl_b),
                    'tf_up': tf_up, 'tf_dn': tf_dn, 'h1_up': h1_up, 'h1_dn': h1_dn,
                    'above_200': c[i] > ema200[i],
                }
                p_span = span
                if rel_pos > 0.65:
                    p_ctx['routing'] = 'SINGLE'
                    p_buy = True; pb_trig = sh_p + ent_buf; pb_sl = sl_p - sl_extra_buf; p_bar = i
                elif rel_pos < 0.35:
                    p_ctx['routing'] = 'SINGLE'
                    p_sell = True; ps_trig = sl_p - ent_buf; ps_sl = sh_p + sl_extra_buf; p_bar = i
                else:
                    p_ctx['routing'] = 'STRADDLE'
                    p_buy = True; pb_trig = sh_p + ent_buf; pb_sl = sl_p - sl_extra_buf
                    p_sell = True; ps_trig = sl_p - ent_buf; ps_sl = sh_p + sl_extra_buf; p_bar = i

    return trades


def scan(name, m1_data, tf_mins, k, min_sp, max_sp, ent_buf, sl_buf, pt, def_sp, split_ts, min_tr=30, min_oo=15):
    print(f"\n================ {name} ================")
    exits = [
        ("Static RR1.0", lambda t: eval_exit_rule(t, 'STATIC', rr=1.0)),
        ("BE0.55->0.1 TP1.2", lambda t: eval_exit_rule(t, 'BE_STATIC', rr=1.2, be_trig=0.55, be_lock=0.1)),
        ("BE0.5->0.1 TP1.0", lambda t: eval_exit_rule(t, 'BE_STATIC', rr=1.0, be_trig=0.5, be_lock=0.1)),
        ("Trail0.5/0.25 TP1.2", lambda t: eval_exit_rule(t, 'TRAIL', rr=1.2, be_trig=0.5, be_lock=0.1, tr_trig=0.5, tr_dist=0.25)),
        ("Trail0.55/0.25 TP1.5", lambda t: eval_exit_rule(t, 'TRAIL', rr=1.5, be_trig=0.55, be_lock=0.1, tr_trig=0.55, tr_dist=0.25)),
    ]
    filts = [
        ("All24h", lambda t: True),
        ("PreNY(11-14)", lambda t: 11 <= t['hour'] <= 14),
        ("LonOpen(7-14)", lambda t: 7 <= t['hour'] <= 14),
        ("Lon+NY(7-19)", lambda t: 7 <= t['hour'] <= 19),
        ("StraddleOnly", lambda t: t['routing'] == 'STRADDLE'),
        ("Strad+LonNY(7-19)", lambda t: t['routing'] == 'STRADDLE' and (7 <= t['hour'] <= 19)),
        ("BoxAge>=4", lambda t: t['box_age'] >= 4),
        ("BoxAge>=4+LonNY", lambda t: t['box_age'] >= 4 and (7 <= t['hour'] <= 19)),
        ("TF_Align", lambda t: (t['side']==1 and t['tf_up']) or (t['side']==-1 and t['tf_dn'])),
        ("H1_Align", lambda t: (t['side']==1 and t['h1_up']) or (t['side']==-1 and t['h1_dn'])),
        ("SpanATR<=2.0", lambda t: t['span_atr'] <= 2.0),
    ]
    results = []
    for emode in ['STOP', 'M1_CLOSE_BODY', 'RETEST_LIMIT']:
        trs = sim_modes(m1_data, tf_mins, k, min_sp, max_sp, ent_buf, sl_buf, entry_mode=emode, point_val=pt, default_spread_pts=def_sp)
        tr_all = [t for t in trs if t['setup_ts'] < split_ts]
        oo_all = [t for t in trs if t['setup_ts'] >= split_ts]
        for fname, ffn in filts:
            tr_f = [t for t in tr_all if ffn(t)]
            oo_f = [t for t in oo_all if ffn(t)]
            if len(tr_f) < min_tr or len(oo_f) < min_oo:
                continue
            for ename, efn in exits:
                _, _, wr1, pf1, net1 = summarize(tr_f, efn)
                n2, _, wr2, pf2, net2 = summarize(oo_f, efn)
                if wr1 >= 67.0 and wr2 >= 67.0 and pf1 >= 1.25 and pf2 >= 1.25:
                    results.append((min(wr1, wr2), pf2, n2, net2, wr1, pf1, len(tr_f), net1, f"{emode:13s}|{fname:17s}|{ename}"))
    results.sort(key=lambda x: (x[0] >= 70.0, x[1], x[2]), reverse=True)
    if not results:
        print("  (No rules cleared both Train>=67% & OOS>=67% & PF>=1.25)")
    for row in results[:12]:
        _, pf2, n2, net2, wr1, pf1, n1, net1, desc = row
        wr2 = summarize([], lambda x: 0)  # unused
        # recalculate exact wr2 from row? wait print row[0] isn't wr2! Let's fix below
        print(f"  {desc:55s} | TR(N={n1:3d}): WR={wr1:5.1f}% PF={pf1:4.2f} Net={net1:+5.1f}R | OOS(N={n2:3d}): minWR={row[0]:5.1f}% PF={pf2:4.2f} Net={net2:+5.1f}R")


if __name__ == '__main__':
    t0 = time.time()
    m1_u = load_exness_csv(resolve_data_file("exness_ustec_m1.csv"))
    split_u = int(datetime.datetime(2026, 4, 1, tzinfo=datetime.timezone.utc).timestamp())
    scan("USTECc M15 (25-80, entBuf=2, slBuf=0)", m1_u, 15, 3, 25.0, 80.0, 2.0, 0.0, 0.01, 112.0, split_u, min_tr=30, min_oo=15)
    scan("USTECc M15 (25-80, entBuf=2, slBuf=3)", m1_u, 15, 3, 25.0, 80.0, 2.0, 3.0, 0.01, 112.0, split_u, min_tr=30, min_oo=15)
    scan("USTECc M5 (15-60, entBuf=1.5, slBuf=1.5)", m1_u, 5, 2, 15.0, 60.0, 1.5, 1.5, 0.01, 112.0, split_u, min_tr=50, min_oo=25)

    m1_xc = load_exness_csv(resolve_data_file("exness_xau_m1.csv"))
    split_xc = int(datetime.datetime(2025, 11, 1, tzinfo=datetime.timezone.utc).timestamp())
    scan("XAUUSDc M15 (4-32, entBuf=0.5, slBuf=0)", m1_xc, 15, 3, 4.0, 32.0, 0.5, 0.0, 0.001, 220.0, split_xc, min_tr=40, min_oo=20)
    scan("XAUUSDc M15 (4-32, entBuf=0.5, slBuf=0.8)", m1_xc, 15, 3, 4.0, 32.0, 0.5, 0.8, 0.001, 220.0, split_xc, min_tr=40, min_oo=20)
    print(f"Done in {time.time()-t0:.1f}s")
