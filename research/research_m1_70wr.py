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


def prepare_m1_context(m1_data):
    ts_m1, o_m1, h_m1, l_m1, c_m1, sp_m1 = m1_data
    n = len(ts_m1)
    m5 = resample_with_m1_map(ts_m1, o_m1, h_m1, l_m1, c_m1, sp_m1, 5)
    m15 = resample_with_m1_map(ts_m1, o_m1, h_m1, l_m1, c_m1, sp_m1, 15)
    h1 = resample_with_m1_map(ts_m1, o_m1, h_m1, l_m1, c_m1, sp_m1, 60)

    # Strictly CLOSED higher-TF bars: index = searchsorted(htf['ts'], ts_m1, side='right') - 2
    m5_idx = np.searchsorted(m5["ts"], ts_m1, side="right") - 2
    m15_idx = np.searchsorted(m15["ts"], ts_m1, side="right") - 2
    h1_idx = np.searchsorted(h1["ts"], ts_m1, side="right") - 2

    m1_e20 = ema_arr(c_m1, 20)
    m1_e50 = ema_arr(c_m1, 50)
    m1_atr = atr_arr(h_m1, l_m1, c_m1, 14)

    m5_e20 = ema_arr(m5["c"], 20)
    m5_e50 = ema_arr(m5["c"], 50)
    m15_e20 = ema_arr(m15["c"], 20)
    m15_e50 = ema_arr(m15["c"], 50)
    h1_e20 = ema_arr(h1["c"], 20)
    h1_e50 = ema_arr(h1["c"], 50)

    hours = np.array([(int(t) // 3600) % 24 for t in ts_m1], dtype=np.int32)

    m5_up = np.zeros(n, dtype=bool)
    m5_dn = np.zeros(n, dtype=bool)
    v5 = m5_idx >= 20
    m5_up[v5] = (m5_e20[m5_idx[v5]] > m5_e50[m5_idx[v5]]) & (m5["c"][m5_idx[v5]] > m5_e20[m5_idx[v5]])
    m5_dn[v5] = (m5_e20[m5_idx[v5]] < m5_e50[m5_idx[v5]]) & (m5["c"][m5_idx[v5]] < m5_e20[m5_idx[v5]])

    m15_up = np.zeros(n, dtype=bool)
    m15_dn = np.zeros(n, dtype=bool)
    v15 = m15_idx >= 20
    m15_up[v15] = (m15_e20[m15_idx[v15]] > m15_e50[m15_idx[v15]]) & (m15["c"][m15_idx[v15]] > m15_e20[m15_idx[v15]])
    m15_dn[v15] = (m15_e20[m15_idx[v15]] < m15_e50[m15_idx[v15]]) & (m15["c"][m15_idx[v15]] < m15_e20[m15_idx[v15]])

    h1_up = np.zeros(n, dtype=bool)
    h1_dn = np.zeros(n, dtype=bool)
    vh1 = h1_idx >= 20
    h1_up[vh1] = (h1_e20[h1_idx[vh1]] > h1_e50[h1_idx[vh1]]) & (h1["c"][h1_idx[vh1]] > h1_e20[h1_idx[vh1]])
    h1_dn[vh1] = (h1_e20[h1_idx[vh1]] < h1_e50[h1_idx[vh1]]) & (h1["c"][h1_idx[vh1]] < h1_e20[h1_idx[vh1]])

    return {
        "n": n, "ts": ts_m1, "o": o_m1, "h": h_m1, "l": l_m1, "c": c_m1, "sp": sp_m1,
        "hours": hours, "m1_e20": m1_e20, "m1_e50": m1_e50, "m1_atr": m1_atr,
        "m5_up": m5_up, "m5_dn": m5_dn, "m15_up": m15_up, "m15_dn": m15_dn,
        "h1_up": h1_up, "h1_dn": h1_dn,
    }


def sim_m1(
    ctx,
    swings,
    min_span,
    max_span,
    ent_buf,
    sl_extra_buf,
    entry_mode="STOP",
    cancel_new_swing=True,
    expiry_bars=20,
    min_body=0.35,
    max_chase_frac=0.50,
    point_val=0.01,
    default_spread_pts=112.0,
    max_spread_pts=500.0,
    max_rr=2.0,
    max_hold=480,
):
    n = ctx["n"]
    ts, o, h, l, c, sp = ctx["ts"], ctx["o"], ctx["h"], ctx["l"], ctx["c"], ctx["sp"]
    hours = ctx["hours"]
    e20, e50, atr = ctx["m1_e20"], ctx["m1_e50"], ctx["m1_atr"]
    m5_up, m5_dn = ctx["m5_up"], ctx["m5_dn"]
    m15_up, m15_dn = ctx["m15_up"], ctx["m15_dn"]
    h1_up, h1_dn = ctx["h1_up"], ctx["h1_dn"]
    is_sh, is_sl, sh_p_arr, sl_p_arr, sh_b_arr, sl_b_arr = swings

    sh_p = math.nan; sh_b = -1
    sl_p = math.nan; sl_b = -1
    last_traded_sh = math.nan; last_traded_sl = math.nan

    p_buy = p_sell = False
    pb_trig = pb_sl = ps_trig = ps_sl = p_span = 0.0
    p_bar = -1
    p_ctx = {}

    in_trade = False
    t_state = None
    trades = []

    for i in range(600, n):
        mo = float(o[i]); mh = float(h[i]); ml = float(l[i]); mc = float(c[i])
        sp_pts = float(sp[i]) if sp[i] > 0.0 else default_spread_pts
        spr = sp_pts * point_val
        hr = int(hours[i])

        if in_trade:
            side = t_state["side"]
            entry = t_state["entry"]
            sl = t_state["sl"]
            risk = t_state["risk"]
            if side == 1:
                fav_r = (mh - entry) / risk
                if ml <= sl:
                    t_state["m1_path"].append((round(fav_r, 3), -1.0, -1.0))
                    t_state["base_r"] = -1.0
                    trades.append(t_state)
                    in_trade = False; t_state = None
                else:
                    t_state["m1_path"].append((round(fav_r, 3), round((ml - entry) / risk, 3), round((mc - entry) / risk, 3)))
                    if len(t_state["m1_path"]) >= max_hold or fav_r >= max_rr:
                        t_state["base_r"] = min(max_rr, fav_r) if fav_r >= max_rr else (mc - entry) / risk
                        trades.append(t_state)
                        in_trade = False; t_state = None
            else:
                ask_h = mh + spr; ask_l = ml + spr; ask_c = mc + spr
                fav_r = (entry - ask_l) / risk
                if ask_h >= sl:
                    t_state["m1_path"].append((round(fav_r, 3), -1.0, -1.0))
                    t_state["base_r"] = -1.0
                    trades.append(t_state)
                    in_trade = False; t_state = None
                else:
                    t_state["m1_path"].append((round(fav_r, 3), round((entry - ask_h) / risk, 3), round((entry - ask_c) / risk, 3)))
                    if len(t_state["m1_path"]) >= max_hold or fav_r >= max_rr:
                        t_state["base_r"] = min(max_rr, fav_r) if fav_r >= max_rr else (entry - ask_c) / risk
                        trades.append(t_state)
                        in_trade = False; t_state = None

        if (not in_trade) and (p_buy or p_sell) and (sp_pts <= max_spread_pts):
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
                        t_state.update({"side": 1, "entry": pb_trig, "sl": pb_sl, "risk": risk, "m1_path": [], "fill_spr": spr})
                    p_buy = p_sell = False
                elif s_hit:
                    risk = ps_sl - ps_trig
                    if risk > 0:
                        in_trade = True; t_state = dict(p_ctx)
                        t_state.update({"side": -1, "entry": ps_trig, "sl": ps_sl, "risk": risk, "m1_path": [], "fill_spr": spr})
                    p_buy = p_sell = False
            elif entry_mode == "M1_CLOSE_BODY":
                b_ok = p_buy and ((mc + spr) > pb_trig) and ((mc - pb_trig) <= max_chase_frac * p_span) and (((mc - mo) / rng_m1) >= min_body)
                s_ok = p_sell and (mc < ps_trig) and ((ps_trig - mc) <= max_chase_frac * p_span) and (((mo - mc) / rng_m1) >= min_body)
                if b_ok:
                    fill = mc + spr
                    risk = fill - pb_sl
                    if risk > 0:
                        in_trade = True; t_state = dict(p_ctx)
                        t_state.update({"side": 1, "entry": fill, "sl": pb_sl, "risk": risk, "m1_path": [], "fill_spr": spr})
                    p_buy = p_sell = False
                elif s_ok:
                    fill = mc
                    risk = ps_sl - fill
                    if risk > 0:
                        in_trade = True; t_state = dict(p_ctx)
                        t_state.update({"side": -1, "entry": fill, "sl": ps_sl, "risk": risk, "m1_path": [], "fill_spr": spr})
                    p_buy = p_sell = False

        # End of M1 bar i: check new causal swings
        new_swing = False
        if is_sh[i]:
            sh_p = float(sh_p_arr[i]); sh_b = int(sh_b_arr[i]); new_swing = True
        if is_sl[i]:
            sl_p = float(sl_p_arr[i]); sl_b = int(sl_b_arr[i]); new_swing = True

        if p_buy or p_sell:
            if (cancel_new_swing and new_swing) or (i - p_bar >= expiry_bars):
                p_buy = p_sell = False

        has_box = (not math.isnan(sh_p)) and (not math.isnan(sl_p)) and (sh_p > sl_p)
        if (not in_trade) and (not p_buy) and (not p_sell) and has_box:
            if hr in (21, 22):
                continue
            span = sh_p - sl_p
            is_fresh = math.isnan(last_traded_sh) or (sh_p != last_traded_sh) or (sl_p != last_traded_sl)
            inside = (sl_p <= mc <= sh_p)
            if (min_span <= span <= max_span) and is_fresh and inside:
                last_traded_sh = sh_p; last_traded_sl = sl_p
                rel_pos = (mc - sl_p) / span
                p_ctx = {
                    "setup_ts": int(ts[i]),
                    "hour": hr,
                    "span": span,
                    "span_atr": span / max(1e-9, float(atr[i])),
                    "box_age": abs(sh_b - sl_b),
                    "m1_up": (e20[i] > e50[i]) and (mc > e20[i]),
                    "m1_dn": (e20[i] < e50[i]) and (mc < e20[i]),
                    "m5_up": bool(m5_up[i]), "m5_dn": bool(m5_dn[i]),
                    "m15_up": bool(m15_up[i]), "m15_dn": bool(m15_dn[i]),
                    "h1_up": bool(h1_up[i]), "h1_dn": bool(h1_dn[i]),
                }
                p_span = span
                if rel_pos > 0.65:
                    p_ctx["routing"] = "SINGLE"
                    p_buy = True; pb_trig = sh_p + ent_buf; pb_sl = sl_p - sl_extra_buf; p_bar = i
                elif rel_pos < 0.35:
                    p_ctx["routing"] = "SINGLE"
                    p_sell = True; ps_trig = sl_p - ent_buf; ps_sl = sh_p + sl_extra_buf; p_bar = i
                else:
                    p_ctx["routing"] = "STRADDLE"
                    p_buy = True; pb_trig = sh_p + ent_buf; pb_sl = sl_p - sl_extra_buf
                    p_sell = True; ps_trig = sl_p - ent_buf; ps_sl = sh_p + sl_extra_buf; p_bar = i

    return trades


def analyze_configs(label, ctx, swings_map, configs, split_ts, pt, def_sp, max_sp_pts, min_tr=40, min_oo=20):
    print(f"\n==================== {label} ====================", flush=True)
    exits = [
        ("Static RR1.5", lambda t: eval_exit_rule(t, "STATIC", rr=1.5)),
        ("Static RR1.0", lambda t: eval_exit_rule(t, "STATIC", rr=1.0)),
        ("BE0.5->0.1 TP1.2", lambda t: eval_exit_rule(t, "BE_STATIC", rr=1.2, be_trig=0.5, be_lock=0.1)),
        ("Trail0.45/0.20 TP1.2", lambda t: eval_exit_rule(t, "TRAIL", rr=1.2, be_trig=0.45, be_lock=0.1, tr_trig=0.45, tr_dist=0.20)),
        ("Trail0.5/0.25 TP1.2", lambda t: eval_exit_rule(t, "TRAIL", rr=1.2, be_trig=0.5, be_lock=0.1, tr_trig=0.5, tr_dist=0.25)),
        ("Trail0.55/0.25 TP1.5", lambda t: eval_exit_rule(t, "TRAIL", rr=1.5, be_trig=0.55, be_lock=0.1, tr_trig=0.55, tr_dist=0.25)),
    ]
    filts = [
        ("All24h", lambda t: True),
        ("Asia(0-6)", lambda t: 0 <= t["hour"] <= 6),
        ("London(7-10)", lambda t: 7 <= t["hour"] <= 10),
        ("PreNY(11-14)", lambda t: 11 <= t["hour"] <= 14),
        ("NYCash(14-19)", lambda t: 14 <= t["hour"] <= 19),
        ("LonOpen(7-14)", lambda t: 7 <= t["hour"] <= 14),
        ("Lon+NY(7-19)", lambda t: 7 <= t["hour"] <= 19),
        ("M5_Align", lambda t: (t["side"] == 1 and t["m5_up"]) or (t["side"] == -1 and t["m5_dn"])),
        ("M15_Align", lambda t: (t["side"] == 1 and t["m15_up"]) or (t["side"] == -1 and t["m15_dn"])),
        ("H1_Align", lambda t: (t["side"] == 1 and t["h1_up"]) or (t["side"] == -1 and t["h1_dn"])),
        ("M15+H1_Align", lambda t: (t["side"] == 1 and t["m15_up"] and t["h1_up"]) or (t["side"] == -1 and t["m15_dn"] and t["h1_dn"])),
        ("StradOnly", lambda t: t["routing"] == "STRADDLE"),
        ("PreNY+M15", lambda t: (11 <= t["hour"] <= 14) and ((t["side"] == 1 and t["m15_up"]) or (t["side"] == -1 and t["m15_dn"]))),
        ("PreNY+H1", lambda t: (11 <= t["hour"] <= 14) and ((t["side"] == 1 and t["h1_up"]) or (t["side"] == -1 and t["h1_dn"]))),
        ("LonNY+H1", lambda t: (7 <= t["hour"] <= 19) and ((t["side"] == 1 and t["h1_up"]) or (t["side"] == -1 and t["h1_dn"]))),
        ("LonNY+M15H1", lambda t: (7 <= t["hour"] <= 19) and ((t["side"] == 1 and t["m15_up"] and t["h1_up"]) or (t["side"] == -1 and t["m15_dn"] and t["h1_dn"]))),
        ("PreNY+Strad", lambda t: (11 <= t["hour"] <= 14) and t["routing"] == "STRADDLE"),
        ("LonOpen+H1", lambda t: (7 <= t["hour"] <= 14) and ((t["side"] == 1 and t["h1_up"]) or (t["side"] == -1 and t["h1_dn"]))),
        ("LowSpr(<12%R)", lambda t: t["fill_spr"] <= 0.12 * t["risk"]),
        ("LowSpr+PreNY", lambda t: (t["fill_spr"] <= 0.12 * t["risk"]) and (11 <= t["hour"] <= 14)),
    ]

    all_hits = []
    near_hits = []
    for cname, k, mn, mx, eb, slb, emode, cns, expb in configs:
        trs = sim_m1(
            ctx, swings_map[k], mn, mx, eb, slb,
            entry_mode=emode, cancel_new_swing=cns, expiry_bars=expb,
            point_val=pt, default_spread_pts=def_sp, max_spread_pts=max_sp_pts,
        )
        n0, w0, wr0, pf0, net0 = summarize(trs, exits[0][1])
        tr_all = [t for t in trs if t["setup_ts"] < split_ts]
        oo_all = [t for t in trs if t["setup_ts"] >= split_ts]
        print(f"  [Config] {cname:34s} | RawAll(1.5): N={n0:4d} WR={wr0:5.1f}% PF={pf0:4.2f} Net={net0:+6.1f}R | TR={len(tr_all)} OOS={len(oo_all)}", flush=True)

        for fname, ffn in filts:
            tr_f = [t for t in tr_all if ffn(t)]
            oo_f = [t for t in oo_all if ffn(t)]
            if len(tr_f) < min_tr or len(oo_f) < min_oo:
                continue
            for ename, efn in exits:
                n1, _, wr1, pf1, net1 = summarize(tr_f, efn)
                n2, _, wr2, pf2, net2 = summarize(oo_f, efn)
                if pf1 >= 1.15 and pf2 >= 1.15 and wr1 >= 65.0 and wr2 >= 65.0:
                    row = (min(wr1, wr2), wr2, pf2, n2, net2, wr1, pf1, n1, net1, f"{cname}|{fname}|{ename}")
                    if wr1 >= 70.0 and wr2 >= 70.0:
                        all_hits.append(row)
                    else:
                        near_hits.append(row)

    all_hits.sort(key=lambda x: (x[0], x[2], x[3]), reverse=True)
    near_hits.sort(key=lambda x: (x[0], x[2], x[3]), reverse=True)
    print(f"\n  --- M1 >= 70% BOTH TRAIN & OOS (N_tr>={min_tr}, N_oo>={min_oo}, PF>=1.15) ---", flush=True)
    if not all_hits:
        print("  (NONE >= 70% on BOTH Train & OOS)", flush=True)
    for r in all_hits[:15]:
        print(f"    {r[9]:68s} | TR(N={r[7]:3d}): WR={r[5]:5.1f}% PF={r[6]:4.2f} Net={r[8]:+5.1f}R | OOS(N={r[3]:3d}): WR={r[1]:5.1f}% PF={r[2]:4.2f} Net={r[4]:+5.1f}R", flush=True)
    if near_hits:
        print(f"\n  --- TOP M1 NEAR-70% (65-69.9% Both Train & OOS) ---", flush=True)
        for r in near_hits[:10]:
            print(f"    {r[9]:68s} | TR(N={r[7]:3d}): WR={r[5]:5.1f}% PF={r[6]:4.2f} Net={r[8]:+5.1f}R | OOS(N={r[3]:3d}): WR={r[1]:5.1f}% PF={r[2]:4.2f} Net={r[4]:+5.1f}R", flush=True)


if __name__ == "__main__":
    t0 = time.time()
    print("Loading USTECc M1...", flush=True)
    m1_u = load_exness_csv(resolve_data_file("exness_ustec_m1.csv"))
    ctx_u = prepare_m1_context(m1_u)
    sw_u = {k: compute_tf_swings(ctx_u["h"], ctx_u["l"], k) for k in (3, 5, 8)}
    split_u = int(datetime.datetime(2026, 4, 1, tzinfo=datetime.timezone.utc).timestamp())
    u_configs = [
        ("K3_10-35_eb1.5_sl0_STOP",      3, 10.0, 35.0, 1.5, 0.0, "STOP",          True,  20),
        ("K3_15-45_eb2.0_sl3_STOP",      3, 15.0, 45.0, 2.0, 3.0, "STOP",          True,  20),
        ("K3_15-45_eb2.0_sl3_M1CLOSE",   3, 15.0, 45.0, 2.0, 3.0, "M1_CLOSE_BODY", True,  20),
        ("K5_15-60_eb2.0_sl0_STOP",      5, 15.0, 60.0, 2.0, 0.0, "STOP",          True,  25),
        ("K5_15-60_eb2.0_sl3_STOP",      5, 15.0, 60.0, 2.0, 3.0, "STOP",          True,  25),
        ("K5_15-60_eb2.0_sl3_M1CLOSE",   5, 15.0, 60.0, 2.0, 3.0, "M1_CLOSE_BODY", True,  25),
        ("K8_20-70_eb2.0_sl3_STOP",      8, 20.0, 70.0, 2.0, 3.0, "STOP",          True,  30),
        ("K5_15-60_eb2.0_sl3_NoCan",     5, 15.0, 60.0, 2.0, 3.0, "STOP",          False, 30),
        ("K3_20-60_eb2.0_sl4_STOP",      3, 20.0, 60.0, 2.0, 4.0, "STOP",          True,  25),
    ]
    analyze_configs("USTECc M1 (Train Jan25-Mar26 / OOS Apr26-Nov26)", ctx_u, sw_u, u_configs, split_u, 0.01, 112.0, 500.0, min_tr=40, min_oo=20)

    print("\nLoading XAUUSDc M1...", flush=True)
    m1_x = load_exness_csv(resolve_data_file("exness_xau_m1.csv"))
    ctx_x = prepare_m1_context(m1_x)
    sw_x = {k: compute_tf_swings(ctx_x["h"], ctx_x["l"], k) for k in (3, 5, 8)}
    split_x = int(datetime.datetime(2026, 1, 1, tzinfo=datetime.timezone.utc).timestamp())
    x_configs = [
        ("K3_2-10_eb0.3_sl0_STOP",       3, 2.0, 10.0, 0.3, 0.0, "STOP",          True, 20),
        ("K3_3-12_eb0.4_sl0.8_STOP",     3, 3.0, 12.0, 0.4, 0.8, "STOP",          True, 20),
        ("K3_3-12_eb0.4_sl0.8_M1CLOSE",  3, 3.0, 12.0, 0.4, 0.8, "M1_CLOSE_BODY", True, 20),
        ("K5_3-15_eb0.5_sl0.8_STOP",     5, 3.0, 15.0, 0.5, 0.8, "STOP",          True, 25),
        ("K5_3-15_eb0.5_sl0.8_M1CLOSE",  5, 3.0, 15.0, 0.5, 0.8, "M1_CLOSE_BODY", True, 25),
        ("K8_4-20_eb0.5_sl1.0_STOP",     8, 4.0, 20.0, 0.5, 1.0, "STOP",          True, 30),
        ("K5_3-15_eb0.5_sl1.0_NoCan",    5, 3.0, 15.0, 0.5, 1.0, "STOP",          False, 30),
    ]
    analyze_configs("XAUUSDc M1 (Train 2024-2025 / OOS 2026)", ctx_x, sw_x, x_configs, split_x, 0.001, 220.0, 1000.0, min_tr=40, min_oo=20)
    print(f"\nDone M1 search in {time.time()-t0:.1f}s")
