import datetime
import math
import time
import numpy as np
from paths import resolve_data_file, resolve_mt5_port_dir, resolve_wine_prefix, get_mt5_login, get_mt5_server
from discover_70wr import load_exness_csv, resample_with_m1_map, ema_arr, atr_arr, compute_tf_swings
from research_scalp_deep import prepare_ctx, eval_scalp_exit, scalp_stats


def sim_rr1_modes(
    ctx,
    tf_mins,
    k,
    min_span,
    max_span,
    ent_buf,
    sl_extra_buf,
    entry_mode="STOP",  # 'STOP', 'M1_CLOSE_BODY', 'RETEST_EDGE', 'RETEST_QUARTER'
    cancel_new_swing=True,
    expiry_bars=15,
    min_body=0.35,
    max_chase_frac=0.50,
    retest_wait_m1=10,
    point_val=0.01,
    default_spread_pts=112.0,
    max_spread_pts=500.0,
    max_rr=2.5,
    max_hold_m1=960,
):
    ts_m1, o_m1, h_m1, l_m1, c_m1, sp_m1 = ctx["m1"]
    tf = resample_with_m1_map(ts_m1, o_m1, h_m1, l_m1, c_m1, sp_m1, tf_mins)
    n = tf["n"]
    ts, o, h, l, c = tf["ts"], tf["o"], tf["h"], tf["l"], tf["c"]
    m1_s, m1_e = tf["m1_s"], tf["m1_e"]

    e20 = ema_arr(c, 20)
    e50 = ema_arr(c, 50)
    e200 = ema_arr(c, 200)
    atr14 = atr_arr(h, l, c, 14)

    m5_up, m5_dn = ctx["make_htf"](ctx["m5"], ts)
    m15_up, m15_dn = ctx["make_htf"](ctx["m15"], ts)
    h1_up, h1_dn = ctx["make_htf"](ctx["h1"], ts)
    hours = [(int(t) // 3600) % 24 for t in ts]

    is_sh, is_sl, sh_p_arr, sl_p_arr, sh_b_arr, sl_b_arr = compute_tf_swings(h, l, k)

    sh_p = math.nan; sh_b = -1
    sl_p = math.nan; sl_b = -1
    last_traded_sh = math.nan; last_traded_sl = math.nan

    p_buy = p_sell = False
    pb_trig = pb_sl = ps_trig = ps_sl = p_span = 0.0
    p_bar = -1
    p_ctx = {}

    ret_side = 0; ret_price = ret_sl = 0.0; ret_rem = 0
    just_filled_this_m1 = False

    in_trade = False
    t_state = None
    trades = []
    start_i = max(200, 2 * k + 1)

    for i in range(start_i, n):
        s_m1 = int(m1_s[i])
        e_m1 = int(m1_e[i])
        for m in range(s_m1, e_m1):
            mo = float(o_m1[m]); mh = float(h_m1[m]); ml = float(l_m1[m]); mc = float(c_m1[m])
            sp_pts = float(sp_m1[m]) if sp_m1[m] > 0.0 else default_spread_pts
            spr = sp_pts * point_val
            just_filled_this_m1 = False

            if in_trade:
                side = t_state["side"]; entry = t_state["entry"]; sl = t_state["sl"]; risk = t_state["risk"]
                if side == 1:
                    fav_r = (mh - entry) / risk
                    if ml <= sl:
                        t_state["m1_path"].append((round(fav_r, 3), -1.0, -1.0))
                        t_state["base_r"] = -1.0
                        trades.append(t_state); in_trade = False; t_state = None
                    else:
                        t_state["m1_path"].append((round(fav_r, 3), round((ml - entry) / risk, 3), round((mc - entry) / risk, 3)))
                        if len(t_state["m1_path"]) >= max_hold_m1 or fav_r >= max_rr:
                            t_state["base_r"] = min(max_rr, fav_r) if fav_r >= max_rr else (mc - entry) / risk
                            trades.append(t_state); in_trade = False; t_state = None
                else:
                    ask_h = mh + spr; ask_l = ml + spr; ask_c = mc + spr
                    fav_r = (entry - ask_l) / risk
                    if ask_h >= sl:
                        t_state["m1_path"].append((round(fav_r, 3), -1.0, -1.0))
                        t_state["base_r"] = -1.0
                        trades.append(t_state); in_trade = False; t_state = None
                    else:
                        t_state["m1_path"].append((round(fav_r, 3), round((entry - ask_h) / risk, 3), round((entry - ask_c) / risk, 3)))
                        if len(t_state["m1_path"]) >= max_hold_m1 or fav_r >= max_rr:
                            t_state["base_r"] = min(max_rr, fav_r) if fav_r >= max_rr else (entry - ask_c) / risk
                            trades.append(t_state); in_trade = False; t_state = None

            # Retest limit check (conservative: only fill if bar doesn't hit SL, and exit checks start NEXT M1 bar)
            if (not in_trade) and ret_side != 0 and (sp_pts <= max_spread_pts):
                if ret_side == 1:
                    if (ml + spr) <= ret_price and (ml > ret_sl):
                        risk = ret_price - ret_sl
                        if risk > 0:
                            in_trade = True; just_filled_this_m1 = True
                            t_state = dict(p_ctx)
                            t_state.update({"side": 1, "entry": ret_price, "sl": ret_sl, "risk": risk, "m1_path": []})
                        ret_side = 0
                    elif ml <= ret_sl:
                        ret_side = 0
                    else:
                        ret_rem -= 1
                        if ret_rem <= 0: ret_side = 0
                elif ret_side == -1:
                    if mh >= ret_price and ((mh + spr) < ret_sl):
                        risk = ret_sl - ret_price
                        if risk > 0:
                            in_trade = True; just_filled_this_m1 = True
                            t_state = dict(p_ctx)
                            t_state.update({"side": -1, "entry": ret_price, "sl": ret_sl, "risk": risk, "m1_path": []})
                        ret_side = 0
                    elif (mh + spr) >= ret_sl:
                        ret_side = 0
                    else:
                        ret_rem -= 1
                        if ret_rem <= 0: ret_side = 0

            if (not in_trade) and (not just_filled_this_m1) and ret_side == 0 and (p_buy or p_sell) and (sp_pts <= max_spread_pts):
                rng_m1 = max(1e-9, mh - ml)
                if entry_mode == "STOP":
                    b_hit = p_buy and ((mh + spr) >= pb_trig)
                    s_hit = p_sell and (ml <= ps_trig)
                    if b_hit and s_hit:
                        if abs((mo + spr) - pb_trig) <= abs(mo - ps_trig): s_hit = False
                        else: b_hit = False
                    if b_hit:
                        risk = pb_trig - pb_sl
                        if risk > 0:
                            in_trade = True; t_state = dict(p_ctx)
                            t_state.update({"side": 1, "entry": pb_trig, "sl": pb_sl, "risk": risk, "m1_path": []})
                        p_buy = p_sell = False
                    elif s_hit:
                        risk = ps_sl - ps_trig
                        if risk > 0:
                            in_trade = True; t_state = dict(p_ctx)
                            t_state.update({"side": -1, "entry": ps_trig, "sl": ps_sl, "risk": risk, "m1_path": []})
                        p_buy = p_sell = False
                elif entry_mode == "M1_CLOSE_BODY":
                    b_ok = p_buy and ((mc + spr) > pb_trig) and ((mc - pb_trig) <= max_chase_frac * p_span) and (((mc - mo) / rng_m1) >= min_body)
                    s_ok = p_sell and (mc < ps_trig) and ((ps_trig - mc) <= max_chase_frac * p_span) and (((mo - mc) / rng_m1) >= min_body)
                    if b_ok:
                        fill = mc + spr; risk = fill - pb_sl
                        if risk > 0:
                            in_trade = True; t_state = dict(p_ctx)
                            t_state.update({"side": 1, "entry": fill, "sl": pb_sl, "risk": risk, "m1_path": []})
                        p_buy = p_sell = False
                    elif s_ok:
                        fill = mc; risk = ps_sl - fill
                        if risk > 0:
                            in_trade = True; t_state = dict(p_ctx)
                            t_state.update({"side": -1, "entry": fill, "sl": ps_sl, "risk": risk, "m1_path": []})
                        p_buy = p_sell = False
                elif entry_mode in ("RETEST_EDGE", "RETEST_QUARTER"):
                    pull = 0.0 if entry_mode == "RETEST_EDGE" else 0.25 * p_span
                    b_ok = p_buy and ((mc + spr) > pb_trig) and (((mc - mo) / rng_m1) >= min_body)
                    s_ok = p_sell and (mc < ps_trig) and (((mo - mc) / rng_m1) >= min_body)
                    if b_ok:
                        ret_side = 1; ret_price = pb_trig - pull; ret_sl = pb_sl; ret_rem = retest_wait_m1
                        p_buy = p_sell = False
                    elif s_ok:
                        ret_side = -1; ret_price = ps_trig + pull; ret_sl = ps_sl; ret_rem = retest_wait_m1
                        p_buy = p_sell = False

        new_swing = False
        if is_sh[i]: sh_p = float(sh_p_arr[i]); sh_b = int(sh_b_arr[i]); new_swing = True
        if is_sl[i]: sl_p = float(sl_p_arr[i]); sl_b = int(sl_b_arr[i]); new_swing = True

        if p_buy or p_sell:
            if (cancel_new_swing and new_swing) or (i - p_bar >= expiry_bars):
                p_buy = p_sell = False

        has_box = (not math.isnan(sh_p)) and (not math.isnan(sl_p)) and (sh_p > sl_p)
        if (not in_trade) and ret_side == 0 and (not p_buy) and (not p_sell) and has_box:
            hr = hours[i]
            if hr in (21, 22): continue
            span = sh_p - sl_p
            is_fresh = math.isnan(last_traded_sh) or (sh_p != last_traded_sh) or (sl_p != last_traded_sl)
            if (min_span <= span <= max_span) and is_fresh and (sl_p <= float(c[i]) <= sh_p):
                last_traded_sh = sh_p; last_traded_sl = sl_p
                rel = (float(c[i]) - sl_p) / span
                p_ctx = {
                    "setup_ts": int(ts[i]), "hour": hr, "span": span,
                    "span_atr": span / max(1e-9, float(atr14[i])),
                    "box_age": abs(sh_b - sl_b),
                    "tf_up": bool((e20[i] > e50[i]) and (c[i] > e50[i])),
                    "tf_dn": bool((e20[i] < e50[i]) and (c[i] < e50[i])),
                    "above_200": bool(c[i] > e200[i]),
                    "m5_up": bool(m5_up[i]), "m5_dn": bool(m5_dn[i]),
                    "m15_up": bool(m15_up[i]), "m15_dn": bool(m15_dn[i]),
                    "h1_up": bool(h1_up[i]), "h1_dn": bool(h1_dn[i]),
                }
                p_span = span
                if rel > 0.65:
                    p_ctx["routing"] = "SINGLE"; p_buy = True; pb_trig = sh_p + ent_buf; pb_sl = sl_p - sl_extra_buf; p_bar = i
                elif rel < 0.35:
                    p_ctx["routing"] = "SINGLE"; p_sell = True; ps_trig = sl_p - ent_buf; ps_sl = sh_p + sl_extra_buf; p_bar = i
                else:
                    p_ctx["routing"] = "STRADDLE"
                    p_buy = True; pb_trig = sh_p + ent_buf; pb_sl = sl_p - sl_extra_buf
                    p_sell = True; ps_trig = sl_p - ent_buf; ps_sl = sh_p + sl_extra_buf; p_bar = i
    return trades


def scan_rr1(label, specs, mkt_days, split_ts, min_tr=25, min_oo=15):
    print(f"\n==================== REALIZED RR >= 1:1.0 SEARCH: {label} ====================", flush=True)
    exits = [
        ("STATIC_1.00",         {"kind": "STATIC", "rr": 1.00}),
        ("STATIC_1.20",         {"kind": "STATIC", "rr": 1.20}),
        ("STATIC_1.50",         {"kind": "STATIC", "rr": 1.50}),
        ("BE1.05->1.00_TP1.80", {"kind": "BE_STATIC", "rr": 1.80, "be_trig": 1.05, "be_lock": 1.00}),
    ]
    sess = [
        ("All24h",       lambda t: True),
        ("Lon+NY(7-19)", lambda t: 7 <= t["hour"] <= 19),
        ("Peak(13-20)",  lambda t: 13 <= t["hour"] <= 20),
        ("PreNY(11-14)", lambda t: 11 <= t["hour"] <= 14),
        ("LonOpen(7-14)",lambda t: 7 <= t["hour"] <= 14),
        ("NYCash(14-19)",lambda t: 14 <= t["hour"] <= 19),
    ]
    filts = [
        ("Any",       lambda t: True),
        ("Strad",     lambda t: t["routing"] == "STRADDLE"),
        ("M15",       lambda t: (t["side"] == 1 and t["m15_up"]) or (t["side"] == -1 and t["m15_dn"])),
        ("H1",        lambda t: (t["side"] == 1 and t["h1_up"]) or (t["side"] == -1 and t["h1_dn"])),
        ("M15+H1",    lambda t: (t["side"] == 1 and t["m15_up"] and t["h1_up"]) or (t["side"] == -1 and t["m15_dn"] and t["h1_dn"])),
        ("EMA200",    lambda t: (t["side"] == 1 and t["above_200"]) or (t["side"] == -1 and not t["above_200"])),
        ("Strad+H1",  lambda t: t["routing"] == "STRADDLE" and ((t["side"] == 1 and t["h1_up"]) or (t["side"] == -1 and t["h1_dn"]))),
        ("Strad+M15", lambda t: t["routing"] == "STRADDLE" and ((t["side"] == 1 and t["m15_up"]) or (t["side"] == -1 and t["m15_dn"]))),
        ("BoxAge>=6", lambda t: t["box_age"] >= 6),
        ("SpanATR<=2",lambda t: t["span_atr"] <= 2.0),
    ]

    hits_70 = []
    hits_60 = []
    best_by_tf = {}

    for cname, tf_tag, trs in specs:
        tr_all = [t for t in trs if t["setup_ts"] < split_ts]
        oo_all = [t for t in trs if t["setup_ts"] >= split_ts]
        for sn, sf in sess:
            ts1 = [t for t in tr_all if sf(t)]
            ts2 = [t for t in oo_all if sf(t)]
            for fn, ff in filts:
                f1 = [t for t in ts1 if ff(t)]
                f2 = [t for t in ts2 if ff(t)]
                if len(f1) < min_tr or len(f2) < min_oo:
                    continue
                pd = (len(f1) + len(f2)) / mkt_days
                for en, er in exits:
                    n1, _, wr1, pf1, rr1, net1 = scalp_stats(f1, er)
                    n2, _, wr2, pf2, rr2, net2 = scalp_stats(f2, er)
                    if rr1 >= 0.98 and rr2 >= 0.98 and pf1 >= 1.20 and pf2 >= 1.20:
                        mwr = min(wr1, wr2)
                        row = (mwr, min(pf1, pf2), pd, wr1, pf1, rr1, n1, net1, wr2, pf2, rr2, n2, net2, f"{cname}|{sn}|{fn}|{en}")
                        if mwr >= 70.0:
                            hits_70.append(row)
                        elif mwr >= 56.0:
                            hits_60.append(row)
                        prev = best_by_tf.get(tf_tag)
                        if prev is None or (row[0], row[1]) > (prev[0], prev[1]):
                            best_by_tf[tf_tag] = row

    hits_70.sort(key=lambda x: (x[0], x[1], x[2]), reverse=True)
    hits_60.sort(key=lambda x: (x[0], x[1], x[2]), reverse=True)

    print(f"\n  >>> HITS WR >= 70% BOTH TRAIN & OOS AT REALIZED RR >= 1:1.0: {len(hits_70)}", flush=True)
    for r in hits_70[:15]:
        print(f"    [{r[2]:4.2f}/d] {r[13]:64s} | TR({r[6]:4d}): WR={r[3]:5.1f}% PF={r[4]:4.2f} RR=1:{r[5]:.2f} Net={r[7]:+5.1f}R | OOS({r[11]:4d}): WR={r[8]:5.1f}% PF={r[9]:4.2f} RR=1:{r[10]:.2f} Net={r[12]:+5.1f}R", flush=True)

    print(f"\n  >>> CEILING BY TIMEFRAME (Highest OOS-Verified WR at Realized RR >= 1:1.0, PF>=1.20):", flush=True)
    for tf_tag in sorted(best_by_tf.keys()):
        r = best_by_tf[tf_tag]
        print(f"    [{tf_tag:4s}] [{r[2]:4.2f}/d] {r[13]:58s} | TR({r[6]:4d}): WR={r[3]:5.1f}% PF={r[4]:4.2f} RR=1:{r[5]:.2f} | OOS({r[11]:4d}): WR={r[8]:5.1f}% PF={r[9]:4.2f} RR=1:{r[10]:.2f}", flush=True)

    print(f"\n  >>> TOP OVERALL (WR >= 56%, PF >= 1.20, RR >= 1:1.0):", flush=True)
    for r in hits_60[:15]:
        print(f"    [{r[2]:4.2f}/d] {r[13]:64s} | TR({r[6]:4d}): WR={r[3]:5.1f}% PF={r[4]:4.2f} RR=1:{r[5]:.2f} Net={r[7]:+5.1f}R | OOS({r[11]:4d}): WR={r[8]:5.1f}% PF={r[9]:4.2f} RR=1:{r[10]:.2f} Net={r[12]:+5.1f}R", flush=True)


if __name__ == "__main__":
    t0 = time.time()
    print("Loading USTECc M1...", flush=True)
    m1_u = load_exness_csv(resolve_data_file("exness_ustec_m1.csv"))
    ctx_u = prepare_ctx(m1_u)
    split_u = int(datetime.datetime(2026, 4, 1, tzinfo=datetime.timezone.utc).timestamp())
    u_specs = [
        ("M1_K5_15-70_sl3_STOP",     "M1",  sim_rr1_modes(ctx_u, 1, 5, 15.0, 70.0, 2.0, 3.0, "STOP",          False, 30)),
        ("M1_K12_25-80_sl3_STOP",    "M1",  sim_rr1_modes(ctx_u, 1, 12,25.0, 80.0, 2.0, 3.0, "STOP",          False, 45)),
        ("M1_K5_15-70_sl3_M1CL",     "M1",  sim_rr1_modes(ctx_u, 1, 5, 15.0, 70.0, 2.0, 3.0, "M1_CLOSE_BODY", False, 30)),
        ("M1_K5_15-70_sl3_RETEST0",  "M1",  sim_rr1_modes(ctx_u, 1, 5, 15.0, 70.0, 2.0, 3.0, "RETEST_EDGE",   False, 30)),
        ("M1_K5_15-70_sl3_RET25",    "M1",  sim_rr1_modes(ctx_u, 1, 5, 15.0, 70.0, 2.0, 3.0, "RETEST_QUARTER",False, 30)),
        ("M5_K2_15-65_sl3_STOP",     "M5",  sim_rr1_modes(ctx_u, 5, 2, 15.0, 65.0, 2.0, 3.0, "STOP",          False, 15)),
        ("M15_K3_25-80_sl3_STOP",    "M15", sim_rr1_modes(ctx_u, 15,3, 25.0, 80.0, 2.0, 3.0, "STOP",          True,  15)),
        ("M15_K3_25-80_sl3_M1CL",    "M15", sim_rr1_modes(ctx_u, 15,3, 25.0, 80.0, 2.0, 3.0, "M1_CLOSE_BODY", True,  15)),
        ("M15_K3_25-80_sl3_RETEST0", "M15", sim_rr1_modes(ctx_u, 15,3, 25.0, 80.0, 2.0, 3.0, "RETEST_EDGE",   True,  15)),
        ("M15_K3_25-80_sl3_RET25",   "M15", sim_rr1_modes(ctx_u, 15,3, 25.0, 80.0, 2.0, 3.0, "RETEST_QUARTER",True,  15)),
        ("M30_K3_30-110_sl3_STOP",   "M30", sim_rr1_modes(ctx_u, 30,3, 30.0,110.0, 2.0, 3.0, "STOP",          True,  15)),
    ]
    scan_rr1("USTECc", u_specs, 493, split_u, min_tr=25, min_oo=15)

    print("\nLoading XAUUSDc M1...", flush=True)
    m1_x = load_exness_csv(resolve_data_file("exness_xau_m1.csv"))
    ctx_x = prepare_ctx(m1_x)
    split_x = int(datetime.datetime(2026, 1, 1, tzinfo=datetime.timezone.utc).timestamp())
    x_specs = [
        ("X_M1_K8_5-25_sl1_STOP",    "M1",  sim_rr1_modes(ctx_x, 1, 8, 5.0, 25.0, 0.5, 1.0, "STOP",          False, 35, point_val=0.001, default_spread_pts=220.0, max_spread_pts=1000.0)),
        ("X_M1_K8_5-25_sl1_RET25",   "M1",  sim_rr1_modes(ctx_x, 1, 8, 5.0, 25.0, 0.5, 1.0, "RETEST_QUARTER",False, 35, point_val=0.001, default_spread_pts=220.0, max_spread_pts=1000.0)),
        ("X_M15_K3_5-30_sl1_STOP",   "M15", sim_rr1_modes(ctx_x, 15,3, 5.0, 30.0, 0.5, 1.0, "STOP",          True,  15, point_val=0.001, default_spread_pts=220.0, max_spread_pts=1000.0)),
        ("X_M15_K3_5-30_sl1_RET25",  "M15", sim_rr1_modes(ctx_x, 15,3, 5.0, 30.0, 0.5, 1.0, "RETEST_QUARTER",True,  15, point_val=0.001, default_spread_pts=220.0, max_spread_pts=1000.0)),
        ("X_M30_K3_8-50_sl1_STOP",   "M30", sim_rr1_modes(ctx_x, 30,3, 8.0, 50.0, 0.5, 1.0, "STOP",          True,  15, point_val=0.001, default_spread_pts=220.0, max_spread_pts=1000.0)),
        ("X_M30_K3_8-50_sl1_RET25",  "M30", sim_rr1_modes(ctx_x, 30,3, 8.0, 50.0, 0.5, 1.0, "RETEST_QUARTER",True,  15, point_val=0.001, default_spread_pts=220.0, max_spread_pts=1000.0)),
    ]
    scan_rr1("XAUUSDc", x_specs, 753, split_x, min_tr=25, min_oo=15)
    print(f"\nDone RR>=1:1 search in {time.time()-t0:.1f}s")
