import datetime
import math
import time
from paths import resolve_data_file, resolve_mt5_port_dir, resolve_wine_prefix, get_mt5_login, get_mt5_server
from collections import defaultdict
import numpy as np
from discover_70wr import (
    load_exness_csv,
    resample_with_m1_map,
    ema_arr,
    atr_arr,
    compute_tf_swings,
)


def eval_scalp_exit(tr, rule):
    """
    Causal bar-by-bar M1 exit simulator for scalping rules.
    rule dict keys:
      kind: 'STATIC', 'BE_STATIC', 'TRAIL', 'DELAYED_TRAIL', 'STEP_BE'
      rr, be_trig, be_lock, tr_trig, tr_dist, s2_trig, s2_lock, max_bars (optional time stop)
    """
    kind = rule["kind"]
    rr = rule.get("rr", 1.2)
    be_trig = rule.get("be_trig", 0.45)
    be_lock = rule.get("be_lock", 0.10)
    tr_trig = rule.get("tr_trig", 0.45)
    tr_dist = rule.get("tr_dist", 0.20)
    s2_trig = rule.get("s2_trig", 0.70)
    s2_lock = rule.get("s2_lock", 0.40)
    max_bars = rule.get("max_bars", 9999)

    peak_r = 0.0
    cur_sl_r = -1.0
    path = tr["m1_path"]

    for idx, (fav_r, adv_neg_r, close_r) in enumerate(path):
        if adv_neg_r <= cur_sl_r:
            return cur_sl_r
        if fav_r > peak_r:
            peak_r = fav_r

        if kind == "STATIC":
            if fav_r >= rr:
                return rr
        elif kind == "BE_STATIC":
            if fav_r >= rr:
                return rr
            if peak_r >= be_trig and cur_sl_r < be_lock:
                cur_sl_r = be_lock
        elif kind == "STEP_BE":
            if fav_r >= rr:
                return rr
            if peak_r >= s2_trig and cur_sl_r < s2_lock:
                cur_sl_r = s2_lock
            elif peak_r >= be_trig and cur_sl_r < be_lock:
                cur_sl_r = be_lock
        elif kind in ("TRAIL", "DELAYED_TRAIL"):
            if rr > 0 and fav_r >= rr:
                return rr
            if peak_r >= be_trig and cur_sl_r < be_lock:
                cur_sl_r = be_lock
            if peak_r >= tr_trig:
                new_sl = peak_r - tr_dist
                if new_sl > cur_sl_r:
                    cur_sl_r = new_sl

        if idx + 1 >= max_bars:
            return close_r

    return tr["base_r"]


def scalp_stats(trades, rule):
    if not trades:
        return (0, 0, 0.0, 0.0, 0.0, 0.0)
    rs = [eval_scalp_exit(t, rule) for t in trades]
    wins = [r for r in rs if r > 0]
    losses = [-r for r in rs if r < 0]
    n = len(rs)
    nw = len(wins)
    wr = 100.0 * nw / n
    gp = sum(wins)
    gl = sum(losses)
    pf = (gp / gl) if gl > 0 else (99.9 if gp > 0 else 0.0)
    avg_w = (gp / nw) if nw > 0 else 0.0
    avg_l = (gl / len(losses)) if losses else 0.0
    real_rr = (avg_w / avg_l) if avg_l > 0 else 0.0
    return (n, nw, round(wr, 2), round(pf, 2), round(real_rr, 2), round(sum(rs), 2))


def prepare_ctx(m1_data):
    ts_m1, o_m1, h_m1, l_m1, c_m1, sp_m1 = m1_data
    m5 = resample_with_m1_map(ts_m1, o_m1, h_m1, l_m1, c_m1, sp_m1, 5)
    m15 = resample_with_m1_map(ts_m1, o_m1, h_m1, l_m1, c_m1, sp_m1, 15)
    h1 = resample_with_m1_map(ts_m1, o_m1, h_m1, l_m1, c_m1, sp_m1, 60)

    def make_htf_flags(htf, base_ts):
        idx = np.searchsorted(htf["ts"], base_ts, side="right") - 2
        e20 = ema_arr(htf["c"], 20)
        e50 = ema_arr(htf["c"], 50)
        up = np.zeros(len(base_ts), dtype=bool)
        dn = np.zeros(len(base_ts), dtype=bool)
        v = idx >= 20
        up[v] = (e20[idx[v]] > e50[idx[v]]) & (htf["c"][idx[v]] > e20[idx[v]])
        dn[v] = (e20[idx[v]] < e50[idx[v]]) & (htf["c"][idx[v]] < e20[idx[v]])
        return up, dn

    return {"m1": m1_data, "m5": m5, "m15": m15, "h1": h1, "make_htf": make_htf_flags}


def sim_tf(
    ctx,
    tf_mins,
    k,
    min_span,
    max_span,
    ent_buf,
    sl_extra_buf,
    cancel_new_swing=False,
    expiry_bars=30,
    re_arm_m1_cooldown=0,
    max_hold_m1=240,
    point_val=0.01,
    default_spread_pts=112.0,
    max_spread_pts=500.0,
    max_rr=2.0,
):
    ts_m1, o_m1, h_m1, l_m1, c_m1, sp_m1 = ctx["m1"]
    tf = resample_with_m1_map(ts_m1, o_m1, h_m1, l_m1, c_m1, sp_m1, tf_mins)
    n = tf["n"]
    ts, o, h, l, c = tf["ts"], tf["o"], tf["h"], tf["l"], tf["c"]
    m1_s, m1_e = tf["m1_s"], tf["m1_e"]

    e20 = ema_arr(c, 20)
    e50 = ema_arr(c, 50)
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
    pb_trig = pb_sl = ps_trig = ps_sl = 0.0
    p_bar = -1
    p_ctx = {}

    in_trade = False
    t_state = None
    trades = []
    start_i = max(60, 2 * k + 1)

    for i in range(start_i, n):
        s_m1 = int(m1_s[i])
        e_m1 = int(m1_e[i])
        for m in range(s_m1, e_m1):
            mo = float(o_m1[m]); mh = float(h_m1[m]); ml = float(l_m1[m]); mc = float(c_m1[m])
            sp_pts = float(sp_m1[m]) if sp_m1[m] > 0.0 else default_spread_pts
            spr = sp_pts * point_val

            if in_trade:
                side = t_state["side"]
                entry = t_state["entry"]
                sl = t_state["sl"]
                risk = t_state["risk"]
                if side == 1:
                    fav_r = (mh - entry) / risk
                    if fav_r > t_state["mfe_raw"]:
                        t_state["mfe_raw"] = fav_r
                    if ml <= sl:
                        t_state["m1_path"].append((round(fav_r, 3), -1.0, -1.0))
                        t_state["base_r"] = -1.0
                        t_state["hold_m1"] = len(t_state["m1_path"])
                        trades.append(t_state)
                        in_trade = False; t_state = None
                    else:
                        t_state["m1_path"].append((round(fav_r, 3), round((ml - entry) / risk, 3), round((mc - entry) / risk, 3)))
                        if len(t_state["m1_path"]) >= max_hold_m1 or fav_r >= max_rr:
                            t_state["base_r"] = min(max_rr, fav_r) if fav_r >= max_rr else (mc - entry) / risk
                            t_state["hold_m1"] = len(t_state["m1_path"])
                            trades.append(t_state)
                            in_trade = False; t_state = None
                else:
                    ask_h = mh + spr; ask_l = ml + spr; ask_c = mc + spr
                    fav_r = (entry - ask_l) / risk
                    if fav_r > t_state["mfe_raw"]:
                        t_state["mfe_raw"] = fav_r
                    if ask_h >= sl:
                        t_state["m1_path"].append((round(fav_r, 3), -1.0, -1.0))
                        t_state["base_r"] = -1.0
                        t_state["hold_m1"] = len(t_state["m1_path"])
                        trades.append(t_state)
                        in_trade = False; t_state = None
                    else:
                        t_state["m1_path"].append((round(fav_r, 3), round((entry - ask_h) / risk, 3), round((entry - ask_c) / risk, 3)))
                        if len(t_state["m1_path"]) >= max_hold_m1 or fav_r >= max_rr:
                            t_state["base_r"] = min(max_rr, fav_r) if fav_r >= max_rr else (entry - ask_c) / risk
                            t_state["hold_m1"] = len(t_state["m1_path"])
                            trades.append(t_state)
                            in_trade = False; t_state = None

            if (not in_trade) and (p_buy or p_sell) and (sp_pts <= max_spread_pts):
                b_hit = p_buy and ((mh + spr) >= pb_trig)
                s_hit = p_sell and (ml <= ps_trig)
                if b_hit and s_hit:
                    if abs((mo + spr) - pb_trig) <= abs(mo - ps_trig): s_hit = False
                    else: b_hit = False
                if b_hit:
                    risk = pb_trig - pb_sl
                    if risk > 0:
                        in_trade = True; t_state = dict(p_ctx)
                        t_state.update({"side": 1, "entry": pb_trig, "sl": pb_sl, "risk": risk, "m1_path": [], "mfe_raw": 0.0, "fill_spr": spr, "fill_hr": (int(ts_m1[m]) // 3600) % 24})
                    p_buy = p_sell = False
                elif s_hit:
                    risk = ps_sl - ps_trig
                    if risk > 0:
                        in_trade = True; t_state = dict(p_ctx)
                        t_state.update({"side": -1, "entry": ps_trig, "sl": ps_sl, "risk": risk, "m1_path": [], "mfe_raw": 0.0, "fill_spr": spr, "fill_hr": (int(ts_m1[m]) // 3600) % 24})
                    p_buy = p_sell = False

        # End of TF bar i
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
            hr = hours[i]
            if hr in (21, 22):
                continue
            span = sh_p - sl_p
            is_fresh = math.isnan(last_traded_sh) or (sh_p != last_traded_sh) or (sl_p != last_traded_sl)
            inside = (sl_p <= float(c[i]) <= sh_p)
            if (min_span <= span <= max_span) and is_fresh and inside:
                last_traded_sh = sh_p; last_traded_sl = sl_p
                rel_pos = (float(c[i]) - sl_p) / span
                p_ctx = {
                    "setup_ts": int(ts[i]),
                    "hour": hr,
                    "span": span,
                    "span_atr": span / max(1e-9, float(atr14[i])),
                    "tf_up": bool((e20[i] > e50[i]) and (c[i] > e20[i])),
                    "tf_dn": bool((e20[i] < e50[i]) and (c[i] < e20[i])),
                    "m5_up": bool(m5_up[i]), "m5_dn": bool(m5_dn[i]),
                    "m15_up": bool(m15_up[i]), "m15_dn": bool(m15_dn[i]),
                    "h1_up": bool(h1_up[i]), "h1_dn": bool(h1_dn[i]),
                }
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


def hourly_autopsy(name, trades, mkt_days, rule):
    print(f"\n--- HOURLY AUTOPSY: {name} (N={len(trades)}, MktDays={mkt_days}) ---", flush=True)
    by_hr = defaultdict(list)
    for t in trades:
        by_hr[t["fill_hr"]].append(t)
    for hr in sorted(by_hr.keys()):
        n, w, wr, pf, rrr, net = scalp_stats(by_hr[hr], rule)
        print(f"  UTC {hr:02d} ({(hr+7)%24:02d} WIB) | N={n:4d} ({n/mkt_days:4.2f}/d) | WR={wr:5.1f}% | PF={pf:4.2f} | RR=1:{rrr:.2f} | Net={net:+6.1f}R", flush=True)

    # MFE of SL trades @ Static RR 1.2
    sl_12 = [t for t in trades if eval_scalp_exit(t, {"kind": "STATIC", "rr": 1.2}) < 0]
    if sl_12:
        print(f"  [MFE on losing @ Static 1.2 (N_loss={len(sl_12)})]: " +
              " | ".join(f">={th:.1f}R: {sum(1 for t in sl_12 if t['mfe_raw']>=th)/len(sl_12)*100:.1f}%" for th in [0.3, 0.4, 0.5, 0.6, 0.7]),
              flush=True)


def run_scalp_study(label, ctx, mkt_days, tr_days, oo_days, configs, split_ts, pt, def_sp, max_sp_pts):
    print(f"\n==================== DEEP SCALP STUDY: {label} ====================", flush=True)

    exits = [
        ("Trail0.40/0.20 TP1.2",       {"kind": "TRAIL", "rr": 1.2, "be_trig": 0.40, "be_lock": 0.08, "tr_trig": 0.40, "tr_dist": 0.20}),
        ("Trail0.45/0.20 TP1.2",       {"kind": "TRAIL", "rr": 1.2, "be_trig": 0.45, "be_lock": 0.10, "tr_trig": 0.45, "tr_dist": 0.20}),
        ("DelayTr_BE0.40_Tr0.70/0.25", {"kind": "DELAYED_TRAIL", "rr": 1.2, "be_trig": 0.40, "be_lock": 0.08, "tr_trig": 0.70, "tr_dist": 0.25}),
        ("DelayTr_BE0.45_Tr0.75/0.25", {"kind": "DELAYED_TRAIL", "rr": 1.2, "be_trig": 0.45, "be_lock": 0.10, "tr_trig": 0.75, "tr_dist": 0.25}),
        ("StepBE_0.40->0.10_0.75->0.45 TP1.0", {"kind": "STEP_BE", "rr": 1.0, "be_trig": 0.40, "be_lock": 0.10, "s2_trig": 0.75, "s2_lock": 0.45}),
        ("BE_0.40->0.10_Static0.80",   {"kind": "BE_STATIC", "rr": 0.80, "be_trig": 0.40, "be_lock": 0.10}),
        ("BE_0.45->0.10_Static1.00",   {"kind": "BE_STATIC", "rr": 1.00, "be_trig": 0.45, "be_lock": 0.10}),
        ("Trail0.40/0.20_TimeStop45m", {"kind": "TRAIL", "rr": 1.2, "be_trig": 0.40, "be_lock": 0.08, "tr_trig": 0.40, "tr_dist": 0.20, "max_bars": 45}),
    ]

    sessions = [
        ("All24h",       lambda t: True),
        ("Active(7-19)", lambda t: 7 <= t["hour"] <= 19),
        ("NYExt(11-18)", lambda t: 11 <= t["hour"] <= 18),
        ("LonNY(7-15)",  lambda t: 7 <= t["hour"] <= 15),
        ("PreNY(11-14)", lambda t: 11 <= t["hour"] <= 14),
        ("Lon(7-10)",    lambda t: 7 <= t["hour"] <= 10),
        ("NYCash(14-18)",lambda t: 14 <= t["hour"] <= 18),
        ("NoAsia(7-20)", lambda t: 7 <= t["hour"] <= 20),
    ]
    trends = [
        ("AnyTrend",     lambda t: True),
        ("M5_Align",     lambda t: (t["side"] == 1 and t["m5_up"]) or (t["side"] == -1 and t["m5_dn"])),
        ("M15_Align",    lambda t: (t["side"] == 1 and t["m15_up"]) or (t["side"] == -1 and t["m15_dn"])),
        ("H1_Align",     lambda t: (t["side"] == 1 and t["h1_up"]) or (t["side"] == -1 and t["h1_dn"])),
        ("M15+H1",       lambda t: (t["side"] == 1 and t["m15_up"] and t["h1_up"]) or (t["side"] == -1 and t["m15_dn"] and t["h1_dn"])),
        ("Strad",        lambda t: t["routing"] == "STRADDLE"),
        ("Strad+M15",    lambda t: t["routing"] == "STRADDLE" and ((t["side"] == 1 and t["m15_up"]) or (t["side"] == -1 and t["m15_dn"]))),
    ]

    winners = []
    for cname, tfm, k, mn, mx, eb, slb, cns, expb in configs:
        trs = sim_tf(
            ctx, tfm, k, mn, mx, eb, slb,
            cancel_new_swing=cns, expiry_bars=expb,
            point_val=pt, default_spread_pts=def_sp, max_spread_pts=max_sp_pts,
        )
        tr_all = [t for t in trs if t["setup_ts"] < split_ts]
        oo_all = [t for t in trs if t["setup_ts"] >= split_ts]

        for sname, sfn in sessions:
            tr_s = [t for t in tr_all if sfn(t)]
            oo_s = [t for t in oo_all if sfn(t)]
            for tname, tfn in trends:
                tr_f = [t for t in tr_s if tfn(t)]
                oo_f = [t for t in oo_s if tfn(t)]
                per_day = (len(tr_f) + len(oo_f)) / mkt_days
                if per_day < 1.8 or len(tr_f) < 120 or len(oo_f) < 60:
                    continue
                for ename, rule in exits:
                    n1, w1, wr1, pf1, rrr1, net1 = scalp_stats(tr_f, rule)
                    n2, w2, wr2, pf2, rrr2, net2 = scalp_stats(oo_f, rule)
                    if wr1 >= 68.0 and wr2 >= 68.0 and pf1 >= 1.18 and pf2 >= 1.18:
                        winners.append((
                            per_day,
                            min(wr1, wr2),
                            min(pf1, pf2),
                            wr1, pf1, rrr1, n1, net1,
                            wr2, pf2, rrr2, n2, net2,
                            f"{cname}|{sname}|{tname}|{ename}",
                        ))

    # Bucket by daily frequency
    tiers = [
        ("ULTRA HIGH FREQ (>= 6.0 trade/hari)", [w for w in winners if w[0] >= 6.0]),
        ("HIGH FREQ SCALPING (3.5 - 6.0 trade/hari)", [w for w in winners if 3.5 <= w[0] < 6.0]),
        ("ACTIVE INTRADAY (2.0 - 3.5 trade/hari)", [w for w in winners if 2.0 <= w[0] < 3.5]),
    ]
    for t_lbl, grp in tiers:
        # Prioritize BOTH >= 70%, then highest minPF & minWR
        grp.sort(key=lambda x: (x[1] >= 70.0, x[2] >= 1.25, x[2], x[1], x[0]), reverse=True)
        print(f"\n  >>> {t_lbl} (found={len(grp)})", flush=True)
        for r in grp[:12]:
            pd, mwr, mpf, wr1, pf1, rrr1, n1, net1, wr2, pf2, rrr2, n2, net2, desc = r
            print(
                f"    [{pd:4.2f}/d] {desc:68s} | TR(N={n1:4d}): WR={wr1:5.1f}% PF={pf1:4.2f} RR=1:{rrr1:.2f} Net={net1:+5.1f}R | OOS(N={n2:4d}): WR={wr2:5.1f}% PF={pf2:4.2f} RR=1:{rrr2:.2f} Net={net2:+5.1f}R",
                flush=True,
            )


if __name__ == "__main__":
    t0 = time.time()
    print("Loading USTECc M1...", flush=True)
    m1_u = load_exness_csv(resolve_data_file("exness_ustec_m1.csv"))
    ctx_u = prepare_ctx(m1_u)
    split_u = int(datetime.datetime(2026, 4, 1, tzinfo=datetime.timezone.utc).timestamp())
    # Exact market days from earlier count: 493 total (322 train, 171 oos)
    u_baseline_sc = sim_tf(ctx_u, 1, 5, 15.0, 60.0, 2.0, 3.0, cancel_new_swing=False, expiry_bars=30, point_val=0.01, default_spread_pts=112.0)
    hourly_autopsy("USTECc M1 K5 15-60 sl3 NoCan", u_baseline_sc, 493, {"kind": "TRAIL", "rr": 1.2, "be_trig": 0.40, "be_lock": 0.08, "tr_trig": 0.40, "tr_dist": 0.20})

    u_cfgs = [
        ("M1_K3_12-50_eb1.5_sl2_NoCan", 1,  3, 12.0, 50.0, 1.5, 2.0, False, 20),
        ("M1_K5_15-60_eb2.0_sl3_NoCan", 1,  5, 15.0, 60.0, 2.0, 3.0, False, 30),
        ("M1_K5_20-70_eb2.0_sl5_NoCan", 1,  5, 20.0, 70.0, 2.0, 5.0, False, 30),
        ("M1_K8_15-65_eb2.0_sl3_NoCan", 1,  8, 15.0, 65.0, 2.0, 3.0, False, 35),
        ("M1_K12_20-80_eb2_sl0_NoCan",  1, 12, 20.0, 80.0, 2.0, 0.0, False, 45),
        ("M2_K3_12-60_eb1.5_sl3_NoCan", 2,  3, 12.0, 60.0, 1.5, 3.0, False, 25),
        ("M2_K5_15-70_eb2.0_sl3_NoCan", 2,  5, 15.0, 70.0, 2.0, 3.0, False, 30),
        ("M3_K3_15-70_eb2.0_sl3_NoCan", 3,  3, 15.0, 70.0, 2.0, 3.0, False, 20),
        ("M3_K3_15-70_eb2.0_sl3_CanSw", 3,  3, 15.0, 70.0, 2.0, 3.0, True,  20),
        ("M5_K2_15-70_eb2.0_sl3_NoCan", 5,  2, 15.0, 70.0, 2.0, 3.0, False, 20),
    ]
    run_scalp_study("USTECc (M1/M2/M3/M5, Train Jan25-Mar26 / OOS Apr26-Nov26)", ctx_u, 493, 322, 171, u_cfgs, split_u, 0.01, 112.0, 500.0)

    print("\nLoading XAUUSDc M1...", flush=True)
    m1_x = load_exness_csv(resolve_data_file("exness_xau_m1.csv"))
    ctx_x = prepare_ctx(m1_x)
    split_x = int(datetime.datetime(2026, 1, 1, tzinfo=datetime.timezone.utc).timestamp())
    x_baseline_sc = sim_tf(ctx_x, 1, 5, 3.0, 15.0, 0.4, 0.8, cancel_new_swing=False, expiry_bars=30, point_val=0.001, default_spread_pts=220.0, max_spread_pts=1000.0)
    hourly_autopsy("XAUUSDc M1 K5 3-15 sl0.8 NoCan", x_baseline_sc, 753, {"kind": "TRAIL", "rr": 1.2, "be_trig": 0.40, "be_lock": 0.08, "tr_trig": 0.40, "tr_dist": 0.20})

    x_cfgs = [
        ("M1_K5_3-15_eb0.4_sl0.8_NoCan",  1,  5, 3.0, 15.0, 0.4, 0.8, False, 30),
        ("M1_K8_4-20_eb0.5_sl1.0_NoCan",  1,  8, 4.0, 20.0, 0.5, 1.0, False, 35),
        ("M1_K8_5-25_eb0.5_sl1.2_NoCan",  1,  8, 5.0, 25.0, 0.5, 1.2, False, 35),
        ("M2_K3_3-18_eb0.4_sl0.8_NoCan",  2,  3, 3.0, 18.0, 0.4, 0.8, False, 25),
        ("M3_K3_4-22_eb0.5_sl1.0_NoCan",  3,  3, 4.0, 22.0, 0.5, 1.0, False, 20),
        ("M5_K2_4-22_eb0.5_sl1.0_NoCan",  5,  2, 4.0, 22.0, 0.5, 1.0, False, 20),
    ]
    run_scalp_study("XAUUSDc (M1/M2/M3/M5, Train 2024-2025 / OOS 2026)", ctx_x, 753, 517, 236, x_cfgs, split_x, 0.001, 220.0, 1000.0)
    print(f"\nDone deep scalp study in {time.time()-t0:.1f}s")
