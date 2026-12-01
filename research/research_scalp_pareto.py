import datetime
import math
import time
import numpy as np
from paths import resolve_data_file, resolve_mt5_port_dir, resolve_wine_prefix, get_mt5_login, get_mt5_server
from discover_70wr import load_exness_csv, resample_with_m1_map, ema_arr, atr_arr, compute_tf_swings
from research_scalp_deep import prepare_ctx, sim_tf, eval_scalp_exit, scalp_stats


def sim_m1_concurrent(
    ctx,
    k,
    min_span,
    max_span,
    ent_buf,
    sl_extra_buf,
    max_open=2,
    expiry_bars=25,
    point_val=0.01,
    default_spread_pts=112.0,
    max_spread_pts=500.0,
    max_rr=1.5,
    max_hold_m1=180,
):
    ts_m1, o_m1, h_m1, l_m1, c_m1, sp_m1 = ctx["m1"]
    n = len(ts_m1)
    m5_up, m5_dn = ctx["make_htf"](ctx["m5"], ts_m1)
    m15_up, m15_dn = ctx["make_htf"](ctx["m15"], ts_m1)
    h1_up, h1_dn = ctx["make_htf"](ctx["h1"], ts_m1)
    hours = [(int(t) // 3600) % 24 for t in ts_m1]

    is_sh, is_sl, sh_p_arr, sl_p_arr, sh_b_arr, sl_b_arr = compute_tf_swings(h_m1, l_m1, k)
    sh_p = math.nan; sl_p = math.nan
    last_sh = math.nan; last_sl = math.nan

    p_buy = p_sell = False
    pb_trig = pb_sl = ps_trig = ps_sl = 0.0
    p_bar = -1
    p_ctx = {}

    open_trades = []
    finished = []

    for i in range(600, n):
        mo = float(o_m1[i]); mh = float(h_m1[i]); ml = float(l_m1[i]); mc = float(c_m1[i])
        sp_pts = float(sp_m1[i]) if sp_m1[i] > 0.0 else default_spread_pts
        spr = sp_pts * point_val

        still_open = []
        for t in open_trades:
            side = t["side"]; entry = t["entry"]; sl = t["sl"]; risk = t["risk"]
            if side == 1:
                fav_r = (mh - entry) / risk
                if ml <= sl:
                    t["m1_path"].append((round(fav_r, 3), -1.0, -1.0))
                    t["base_r"] = -1.0
                    finished.append(t)
                else:
                    t["m1_path"].append((round(fav_r, 3), round((ml - entry) / risk, 3), round((mc - entry) / risk, 3)))
                    if len(t["m1_path"]) >= max_hold_m1 or fav_r >= max_rr:
                        t["base_r"] = min(max_rr, fav_r) if fav_r >= max_rr else (mc - entry) / risk
                        finished.append(t)
                    else:
                        still_open.append(t)
            else:
                ask_h = mh + spr; ask_l = ml + spr; ask_c = mc + spr
                fav_r = (entry - ask_l) / risk
                if ask_h >= sl:
                    t["m1_path"].append((round(fav_r, 3), -1.0, -1.0))
                    t["base_r"] = -1.0
                    finished.append(t)
                else:
                    t["m1_path"].append((round(fav_r, 3), round((entry - ask_h) / risk, 3), round((entry - ask_c) / risk, 3)))
                    if len(t["m1_path"]) >= max_hold_m1 or fav_r >= max_rr:
                        t["base_r"] = min(max_rr, fav_r) if fav_r >= max_rr else (entry - ask_c) / risk
                        finished.append(t)
                    else:
                        still_open.append(t)
        open_trades = still_open

        if len(open_trades) < max_open and (p_buy or p_sell) and (sp_pts <= max_spread_pts):
            b_hit = p_buy and ((mh + spr) >= pb_trig)
            s_hit = p_sell and (ml <= ps_trig)
            if b_hit and s_hit:
                if abs((mo + spr) - pb_trig) <= abs(mo - ps_trig): s_hit = False
                else: b_hit = False
            if b_hit:
                risk = pb_trig - pb_sl
                if risk > 0:
                    t = dict(p_ctx); t.update({"side": 1, "entry": pb_trig, "sl": pb_sl, "risk": risk, "m1_path": [], "fill_hr": hours[i]})
                    open_trades.append(t)
                p_buy = p_sell = False
            elif s_hit:
                risk = ps_sl - ps_trig
                if risk > 0:
                    t = dict(p_ctx); t.update({"side": -1, "entry": ps_trig, "sl": ps_sl, "risk": risk, "m1_path": [], "fill_hr": hours[i]})
                    open_trades.append(t)
                p_buy = p_sell = False

        if is_sh[i]: sh_p = float(sh_p_arr[i])
        if is_sl[i]: sl_p = float(sl_p_arr[i])
        if (p_buy or p_sell) and (i - p_bar >= expiry_bars):
            p_buy = p_sell = False

        has_box = (not math.isnan(sh_p)) and (not math.isnan(sl_p)) and (sh_p > sl_p)
        if len(open_trades) < max_open and (not p_buy) and (not p_sell) and has_box:
            hr = hours[i]
            if hr in (21, 22): continue
            span = sh_p - sl_p
            is_fresh = math.isnan(last_sh) or (sh_p != last_sh) or (sl_p != last_sl)
            if (min_span <= span <= max_span) and is_fresh and (sl_p <= mc <= sh_p):
                last_sh = sh_p; last_sl = sl_p
                rel = (mc - sl_p) / span
                p_ctx = {
                    "setup_ts": int(ts_m1[i]), "hour": hr, "span": span,
                    "m5_up": bool(m5_up[i]), "m5_dn": bool(m5_dn[i]),
                    "m15_up": bool(m15_up[i]), "m15_dn": bool(m15_dn[i]),
                    "h1_up": bool(h1_up[i]), "h1_dn": bool(h1_dn[i]),
                }
                if rel > 0.65:
                    p_ctx["routing"] = "SINGLE"; p_buy = True; pb_trig = sh_p + ent_buf; pb_sl = sl_p - sl_extra_buf; p_bar = i
                elif rel < 0.35:
                    p_ctx["routing"] = "SINGLE"; p_sell = True; ps_trig = sl_p - ent_buf; ps_sl = sh_p + sl_extra_buf; p_bar = i
                else:
                    p_ctx["routing"] = "STRADDLE"; p_buy = True; pb_trig = sh_p + ent_buf; pb_sl = sl_p - sl_extra_buf
                    p_sell = True; ps_trig = sl_p - ent_buf; ps_sl = sh_p + sl_extra_buf; p_bar = i
    return finished


def eval_pareto(label, trsets, mkt_days, split_ts):
    print(f"\n==================== PARETO HIGH-FREQ: {label} ====================", flush=True)
    exits = [
        ("BE0.35->0.06_Tr0.35/0.18 TP1.0", {"kind": "TRAIL", "rr": 1.0, "be_trig": 0.35, "be_lock": 0.06, "tr_trig": 0.35, "tr_dist": 0.18}),
        ("BE0.35->0.08_Static0.65",       {"kind": "BE_STATIC", "rr": 0.65, "be_trig": 0.35, "be_lock": 0.08}),
        ("BE0.40->0.08_Tr0.40/0.20 TP1.2",{"kind": "TRAIL", "rr": 1.2, "be_trig": 0.40, "be_lock": 0.08, "tr_trig": 0.40, "tr_dist": 0.20}),
        ("Delay_BE0.35_Tr0.60/0.20 TP1.2",{"kind": "DELAYED_TRAIL", "rr": 1.2, "be_trig": 0.35, "be_lock": 0.08, "tr_trig": 0.60, "tr_dist": 0.20}),
        ("Delay_BE0.40_Tr0.65/0.22 TP1.2",{"kind": "DELAYED_TRAIL", "rr": 1.2, "be_trig": 0.40, "be_lock": 0.08, "tr_trig": 0.65, "tr_dist": 0.22}),
        ("StepBE_0.38->0.08_0.70->0.40",  {"kind": "STEP_BE", "rr": 1.0, "be_trig": 0.38, "be_lock": 0.08, "s2_trig": 0.70, "s2_lock": 0.40}),
    ]
    sess = [
        ("All24h",       lambda t: True),
        ("ExBadHr",      lambda t: t["hour"] in (3, 4, 6, 8, 10, 11, 13, 14, 15, 17, 18, 20, 23)),
        ("Act(6-20)",    lambda t: 6 <= t["hour"] <= 20),
        ("NY+(11-20)",   lambda t: 11 <= t["hour"] <= 20),
        ("Peak(13-20)",  lambda t: 13 <= t["hour"] <= 20),
        ("PreNY(11-14)", lambda t: 11 <= t["hour"] <= 14),
    ]
    tr_filts = [
        ("Any",       lambda t: True),
        ("M5",        lambda t: (t["side"] == 1 and t["m5_up"]) or (t["side"] == -1 and t["m5_dn"])),
        ("M15",       lambda t: (t["side"] == 1 and t["m15_up"]) or (t["side"] == -1 and t["m15_dn"])),
        ("H1",        lambda t: (t["side"] == 1 and t["h1_up"]) or (t["side"] == -1 and t["h1_dn"])),
        ("M15+H1",    lambda t: (t["side"] == 1 and t["m15_up"] and t["h1_up"]) or (t["side"] == -1 and t["m15_dn"] and t["h1_dn"])),
    ]

    all_rows = []
    for cname, trs in trsets:
        tr_all = [t for t in trs if t["setup_ts"] < split_ts]
        oo_all = [t for t in trs if t["setup_ts"] >= split_ts]
        for sn, sf in sess:
            ts1 = [t for t in tr_all if sf(t)]
            ts2 = [t for t in oo_all if sf(t)]
            for fn, ff in tr_filts:
                f1 = [t for t in ts1 if ff(t)]
                f2 = [t for t in ts2 if ff(t)]
                pd = (len(f1) + len(f2)) / mkt_days
                if pd < 2.0 or len(f1) < 120 or len(f2) < 60:
                    continue
                for en, er in exits:
                    n1, _, wr1, pf1, rr1, net1 = scalp_stats(f1, er)
                    n2, _, wr2, pf2, rr2, net2 = scalp_stats(f2, er)
                    if wr1 >= 67.0 and wr2 >= 67.0 and pf1 >= 1.12 and pf2 >= 1.12:
                        all_rows.append((pd, min(wr1, wr2), min(pf1, pf2), wr1, pf1, rr1, n1, net1, wr2, pf2, rr2, n2, net2, f"{cname}|{sn}|{fn}|{en}"))

    buckets = [
        ("6.0+ / hari", lambda x: x[0] >= 6.0),
        ("4.0 - 6.0 / hari", lambda x: 4.0 <= x[0] < 6.0),
        ("2.5 - 4.0 / hari", lambda x: 2.5 <= x[0] < 4.0),
    ]
    for bl, bf in buckets:
        sub = [x for x in all_rows if bf(x)]
        sub.sort(key=lambda x: (x[1] >= 70.0, x[2] >= 1.20, x[2], x[1], x[0]), reverse=True)
        print(f"\n  --- Bucket [{bl}] (found={len(sub)}) ---", flush=True)
        for r in sub[:10]:
            print(f"    [{r[0]:4.2f}/d] {r[13]:65s} | TR({r[6]:4d}): WR={r[3]:5.1f}% PF={r[4]:4.2f} RR=1:{r[5]:.2f} Net={r[7]:+5.1f}R | OOS({r[11]:4d}): WR={r[8]:5.1f}% PF={r[9]:4.2f} RR=1:{r[10]:.2f} Net={r[12]:+5.1f}R", flush=True)


if __name__ == "__main__":
    t0 = time.time()
    m1_u = load_exness_csv(resolve_data_file("exness_ustec_m1.csv"))
    ctx_u = prepare_ctx(m1_u)
    split_u = int(datetime.datetime(2026, 4, 1, tzinfo=datetime.timezone.utc).timestamp())

    u_sets = [
        ("M1_K5_15-70_sl3_MaxO1", sim_tf(ctx_u, 1, 5, 15.0, 70.0, 2.0, 3.0, False, 30, point_val=0.01, default_spread_pts=112.0)),
        ("M1_K5_15-70_sl3_MaxO2", sim_m1_concurrent(ctx_u, 5, 15.0, 70.0, 2.0, 3.0, max_open=2, expiry_bars=30)),
        ("M1_K5_12-70_sl4_MaxO2", sim_m1_concurrent(ctx_u, 5, 12.0, 70.0, 2.0, 4.0, max_open=2, expiry_bars=30)),
        ("M1_K8_15-80_sl3_MaxO2", sim_m1_concurrent(ctx_u, 8, 15.0, 80.0, 2.0, 3.0, max_open=2, expiry_bars=35)),
        ("M1_K12_20-80_sl3_MaxO2", sim_m1_concurrent(ctx_u, 12, 20.0, 80.0, 2.0, 3.0, max_open=2, expiry_bars=45)),
        ("M2_K4_15-75_sl3_MaxO1", sim_tf(ctx_u, 2, 4, 15.0, 75.0, 2.0, 3.0, False, 25, point_val=0.01, default_spread_pts=112.0)),
    ]
    eval_pareto("USTECc High-Freq Concurrent & Lower-BE", u_sets, 493, split_u)

    m1_x = load_exness_csv(resolve_data_file("exness_xau_m1.csv"))
    ctx_x = prepare_ctx(m1_x)
    split_x = int(datetime.datetime(2026, 1, 1, tzinfo=datetime.timezone.utc).timestamp())
    x_sets = [
        ("X_M1_K5_4-20_sl1_MaxO2", sim_m1_concurrent(ctx_x, 5, 4.0, 20.0, 0.4, 1.0, max_open=2, expiry_bars=30, point_val=0.001, default_spread_pts=220.0, max_spread_pts=1000.0)),
        ("X_M1_K8_4-22_sl1_MaxO2", sim_m1_concurrent(ctx_x, 8, 4.0, 22.0, 0.5, 1.0, max_open=2, expiry_bars=35, point_val=0.001, default_spread_pts=220.0, max_spread_pts=1000.0)),
    ]
    eval_pareto("XAUUSDc High-Freq Concurrent & Lower-BE", x_sets, 753, split_x)
    print(f"\nDone Pareto study in {time.time()-t0:.1f}s")
