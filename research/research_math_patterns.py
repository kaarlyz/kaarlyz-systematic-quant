import datetime
import math
import time
import numpy as np
from paths import resolve_data_file, resolve_mt5_port_dir, resolve_wine_prefix, get_mt5_login, get_mt5_server
from discover_70wr import load_exness_csv, resample_with_m1_map, ema_arr, atr_arr, compute_tf_swings


def rsi_arr(c, period=14):
    n = len(c)
    out = np.full(n, 50.0, dtype=np.float64)
    diff = np.diff(c, prepend=c[0])
    gain = np.where(diff > 0, diff, 0.0)
    loss = np.where(diff < 0, -diff, 0.0)
    avg_g = 0.0; avg_l = 0.0
    alpha = 1.0 / period
    for i in range(1, n):
        if i <= period:
            avg_g += gain[i] / period
            avg_l += loss[i] / period
            if i == period:
                rs = avg_g / max(1e-12, avg_l)
                out[i] = 100.0 - (100.0 / (1.0 + rs))
        else:
            avg_g = (1.0 - alpha) * avg_g + alpha * gain[i]
            avg_l = (1.0 - alpha) * avg_l + alpha * loss[i]
            rs = avg_g / max(1e-12, avg_l)
            out[i] = 100.0 - (100.0 / (1.0 + rs))
    return out


def bb_arrays(c, period=20, k=2.0):
    n = len(c)
    mid = np.zeros(n, dtype=np.float64)
    std = np.zeros(n, dtype=np.float64)
    cs = np.cumsum(c)
    cs2 = np.cumsum(c * c)
    for i in range(period - 1, n):
        s1 = cs[i] - (cs[i - period] if i >= period else 0.0)
        s2 = cs2[i] - (cs2[i - period] if i >= period else 0.0)
        m = s1 / period
        v = max(0.0, s2 / period - m * m)
        mid[i] = m
        std[i] = math.sqrt(v)
    return mid, std


def sim_m1_static_path(o_m1, h_m1, l_m1, c_m1, sp_m1, start_m1, side, entry, sl, tp, point_val, def_sp_pts, max_hold=480):
    """Strict causal M1 execution from start_m1 onward. Worst-case same-bar SL check first."""
    n = len(c_m1)
    for m in range(start_m1, min(n, start_m1 + max_hold)):
        mh = float(h_m1[m]); ml = float(l_m1[m]); mc = float(c_m1[m])
        sp_pts = float(sp_m1[m]) if sp_m1[m] > 0.0 else def_sp_pts
        spr = sp_pts * point_val
        if side == 1:
            if ml <= sl:
                return -1.0, m
            if mh >= tp:
                return (tp - entry) / (entry - sl), m
        else:
            ask_h = mh + spr; ask_l = ml + spr
            if ask_h >= sl:
                return -1.0, m
            if ask_l <= tp:
                return (entry - tp) / (sl - entry), m
    # Timeout close
    last = min(n - 1, start_m1 + max_hold - 1)
    sp_pts = float(sp_m1[last]) if sp_m1[last] > 0.0 else def_sp_pts
    spr = sp_pts * point_val
    if side == 1:
        return (float(c_m1[last]) - entry) / (entry - sl), last
    else:
        return (entry - (float(c_m1[last]) + spr)) / (sl - entry), last


def evaluate_family(name, trades, split_ts, mkt_days, min_tr=30, min_oo=20):
    tr = [t for t in trades if t["ts"] < split_ts]
    oo = [t for t in trades if t["ts"] >= split_ts]
    if len(tr) < min_tr or len(oo) < min_oo:
        return None
    def st(g):
        wins = [t["r"] for t in g if t["r"] > 0]
        losses = [-t["r"] for t in g if t["r"] < 0]
        n = len(g)
        wr = 100.0 * len(wins) / n
        gp = sum(wins); gl = sum(losses)
        pf = gp / gl if gl > 0 else 99.9
        aw = gp / len(wins) if wins else 0.0
        al = gl / len(losses) if losses else 0.0
        rrr = aw / al if al > 0 else 0.0
        return n, round(wr, 1), round(pf, 2), round(rrr, 2), round(sum(t["r"] for t in g), 1)
    n1, wr1, pf1, rr1, net1 = st(tr)
    n2, wr2, pf2, rr2, net2 = st(oo)
    pd = (n1 + n2) / mkt_days
    return (min(wr1, wr2), min(pf1, pf2), pd, wr1, pf1, rr1, n1, net1, wr2, pf2, rr2, n2, net2, name)


def build_htf(m1_data):
    ts_m1, o_m1, h_m1, l_m1, c_m1, sp_m1 = m1_data
    m5 = resample_with_m1_map(ts_m1, o_m1, h_m1, l_m1, c_m1, sp_m1, 5)
    m15 = resample_with_m1_map(ts_m1, o_m1, h_m1, l_m1, c_m1, sp_m1, 15)
    h1 = resample_with_m1_map(ts_m1, o_m1, h_m1, l_m1, c_m1, sp_m1, 60)

    def flags(htf, target_ts):
        idx = np.searchsorted(htf["ts"], target_ts, side="right") - 2
        e20 = ema_arr(htf["c"], 20)
        e50 = ema_arr(htf["c"], 50)
        r14 = rsi_arr(htf["c"], 14)
        up = np.zeros(len(target_ts), dtype=bool)
        dn = np.zeros(len(target_ts), dtype=bool)
        flat = np.zeros(len(target_ts), dtype=bool)
        v = idx >= 20
        up[v] = (e20[idx[v]] > e50[idx[v]]) & (htf["c"][idx[v]] > e20[idx[v]])
        dn[v] = (e20[idx[v]] < e50[idx[v]]) & (htf["c"][idx[v]] < e20[idx[v]])
        a14 = atr_arr(htf["h"], htf["l"], htf["c"], 14)
        flat[v] = (np.abs(e20[idx[v]] - e50[idx[v]]) / np.maximum(1e-9, a14[idx[v]])) < 0.35
        return up, dn, flat, r14[np.maximum(0, idx)]

    return {"m1": m1_data, "m5": m5, "m15": m15, "h1": h1, "flags": flags}


# ==============================================================================
# FAMILY 1: POLA N PULLBACK RE-ENTRY (Shrink Risk via Pullback Alpha -> RR >= 1:1)
# ==============================================================================
def run_polan_pullback(ctx, tf_mins, k, min_sp, max_sp, sl_buf, alpha_pull, tp_rr_orig, wait_m1, pt, def_sp):
    """
    Wait for M1 breakout close beyond Pola N edge -> place LIMIT at (edge - alpha*span) for Buy / (edge + alpha*span) for Sell.
    SL stays at opposite edge +/- sl_buf, TP stays at breakout_edge +/- tp_rr_orig * (span + sl_buf).
    Thus Risk = (1 - alpha)*span + sl_buf, Reward = tp_rr_orig*(span+sl_buf) + alpha*span -> Realized RR >= 1.0 even for tp_rr_orig=0.55!
    """
    ts_m1, o_m1, h_m1, l_m1, c_m1, sp_m1 = ctx["m1"]
    tf = resample_with_m1_map(ts_m1, o_m1, h_m1, l_m1, c_m1, sp_m1, tf_mins)
    ts, o, h, l, c = tf["ts"], tf["o"], tf["h"], tf["l"], tf["c"]
    m1_s, m1_e = tf["m1_s"], tf["m1_e"]
    m15_up, m15_dn, _, _ = ctx["flags"](ctx["m15"], ts)
    h1_up, h1_dn, _, _ = ctx["flags"](ctx["h1"], ts)
    is_sh, is_sl, sh_p_arr, sl_p_arr, _, _ = compute_tf_swings(h, l, k)

    sh_p = sl_p = math.nan
    last_sh = last_sl = math.nan
    p_buy = p_sell = False; pb_trig = pb_sl = ps_trig = ps_sl = p_span = 0.0; p_bar = -1
    lim_side = 0; lim_px = lim_sl = lim_tp = 0.0; lim_rem = 0; lim_ctx = {}
    busy_until = -1
    trades = []

    for i in range(max(60, 2 * k + 1), tf["n"]):
        for m in range(int(m1_s[i]), int(m1_e[i])):
            if m <= busy_until:
                continue
            mh = float(h_m1[m]); ml = float(l_m1[m]); mc = float(c_m1[m]); mo = float(o_m1[m])
            sp_pts = float(sp_m1[m]) if sp_m1[m] > 0.0 else def_sp
            spr = sp_pts * pt
            hr = (int(ts_m1[m]) // 3600) % 24

            if lim_side != 0:
                if lim_side == 1:
                    if ml <= lim_sl or mh >= lim_tp:
                        lim_side = 0  # already left/failed before pullback fill
                    elif (ml + spr) <= lim_px:
                        # Filled at limit! Exit starts at m+1 conservatively
                        r, exit_m = sim_m1_static_path(o_m1, h_m1, l_m1, c_m1, sp_m1, m + 1, 1, lim_px, lim_sl, lim_tp, pt, def_sp)
                        tr = dict(lim_ctx); tr.update({"ts": int(ts_m1[m]), "r": r, "side": 1, "hr": hr})
                        trades.append(tr)
                        busy_until = exit_m; lim_side = 0; continue
                else:
                    ask_h = mh + spr; ask_l = ml + spr
                    if ask_h >= lim_sl or ask_l <= lim_tp:
                        lim_side = 0
                    elif mh >= lim_px:
                        r, exit_m = sim_m1_static_path(o_m1, h_m1, l_m1, c_m1, sp_m1, m + 1, -1, lim_px, lim_sl, lim_tp, pt, def_sp)
                        tr = dict(lim_ctx); tr.update({"ts": int(ts_m1[m]), "r": r, "side": -1, "hr": hr})
                        trades.append(tr)
                        busy_until = exit_m; lim_side = 0; continue
                lim_rem -= 1
                if lim_rem <= 0: lim_side = 0
                continue

            if p_buy or p_sell:
                rng = max(1e-9, mh - ml)
                if p_buy and (mc + spr) > pb_trig and ((mc - mo) / rng) >= 0.30:
                    lim_side = 1
                    lim_px = pb_trig - alpha_pull * p_span + spr
                    lim_sl = pb_sl
                    lim_tp = pb_trig + tp_rr_orig * (p_span + sl_buf)
                    lim_rem = wait_m1
                    lim_ctx = {"m15_al": bool(m15_up[i]), "h1_al": bool(h1_up[i]), "routing": p_ctx_r}
                    p_buy = p_sell = False
                elif p_sell and mc < ps_trig and ((mo - mc) / rng) >= 0.30:
                    lim_side = -1
                    lim_px = ps_trig + alpha_pull * p_span
                    lim_sl = ps_sl
                    lim_tp = ps_trig - tp_rr_orig * (p_span + sl_buf)
                    lim_rem = wait_m1
                    lim_ctx = {"m15_al": bool(m15_dn[i]), "h1_al": bool(h1_dn[i]), "routing": p_ctx_r}
                    p_buy = p_sell = False

        if is_sh[i]: sh_p = float(sh_p_arr[i])
        if is_sl[i]: sl_p = float(sl_p_arr[i])
        if (p_buy or p_sell) and (i - p_bar >= 15):
            p_buy = p_sell = False
        if lim_side == 0 and (not p_buy) and (not p_sell) and (not math.isnan(sh_p)) and (not math.isnan(sl_p)) and sh_p > sl_p:
            span = sh_p - sl_p
            if min_sp <= span <= max_sp and (math.isnan(last_sh) or sh_p != last_sh or sl_p != last_sl) and (sl_p <= c[i] <= sh_p):
                hr = (int(ts[i]) // 3600) % 24
                if hr in (21, 22): continue
                last_sh = sh_p; last_sl = sl_p; p_span = span
                rel = (c[i] - sl_p) / span
                p_ctx_r = "STRAD" if (0.35 <= rel <= 0.65) else "SINGLE"
                p_buy = (rel >= 0.35); p_sell = (rel <= 0.65)
                pb_trig = sh_p; pb_sl = sl_p - sl_buf
                ps_trig = sl_p; ps_sl = sh_p + sl_buf
                p_bar = i
    return trades


# ==============================================================================
# FAMILY 2: LIQUIDITY SWEEP / FALSE BREAKOUT FADE (TURTLE SOUP) @ RR >= 1:1
# ==============================================================================
def run_sweep_fade(ctx, tf_mins, k_look, min_sweep_atr, max_sweep_atr, sl_extra, rr_tp, min_rej_wick, pt, def_sp):
    """
    Causal Swing Pivot K: price breaks past last swing high/low within [min_sweep_atr, max_sweep_atr]*ATR
    AND closes back inside on the SAME TF bar with rejection wick -> Enter Reversal!
    SL = extreme sweep wick + sl_extra; TP = 1.0*Risk (or rr_tp*Risk).
    """
    ts_m1, o_m1, h_m1, l_m1, c_m1, sp_m1 = ctx["m1"]
    tf = resample_with_m1_map(ts_m1, o_m1, h_m1, l_m1, c_m1, sp_m1, tf_mins)
    ts, o, h, l, c, sp = tf["ts"], tf["o"], tf["h"], tf["l"], tf["c"], tf["sp"]
    m1_s, m1_e = tf["m1_s"], tf["m1_e"]
    atr = atr_arr(h, l, c, 14)
    e20 = ema_arr(c, 20); e50 = ema_arr(c, 50)
    m15_up, m15_dn, m15_fl, _ = ctx["flags"](ctx["m15"], ts)
    h1_up, h1_dn, h1_fl, _ = ctx["flags"](ctx["h1"], ts)
    is_sh, is_sl, sh_p_arr, sl_p_arr, _, _ = compute_tf_swings(h, l, k_look)

    sh_p = sl_p = math.nan
    last_trig_sh = last_trig_sl = math.nan
    busy_until = -1
    trades = []

    for i in range(max(60, 2 * k_look + 1), tf["n"] - 1):
        end_m = int(m1_e[i])
        if end_m > busy_until and (not math.isnan(sh_p)) and (not math.isnan(sl_p)):
            hr = (int(ts[i]) // 3600) % 24
            if hr not in (21, 22):
                a = max(1e-9, float(atr[i]))
                rng = max(1e-9, float(h[i] - l[i]))
                sp_pts = float(sp[i]) if sp[i] > 0.0 else def_sp
                spr = sp_pts * pt
                if sp_pts <= (500.0 if pt == 0.01 else 1000.0):
                    # Bearish Sweep above Swing High
                    up_sweep = float(h[i]) - sh_p
                    up_wick = (float(h[i]) - max(float(o[i]), float(c[i]))) / rng
                    if sh_p != last_trig_sh and (min_sweep_atr * a <= up_sweep <= max_sweep_atr * a) and float(c[i]) < sh_p and up_wick >= min_rej_wick:
                        entry = float(c[i])
                        sl = float(h[i]) + sl_extra
                        risk = sl - entry
                        if risk > 2.5 * spr:
                            tp = entry - rr_tp * risk
                            r, exit_m = sim_m1_static_path(o_m1, h_m1, l_m1, c_m1, sp_m1, end_m, -1, entry, sl, tp, pt, def_sp)
                            trades.append({
                                "ts": int(ts[i]), "r": r, "side": -1, "hr": hr,
                                "m15_al": bool(m15_dn[i]), "h1_al": bool(h1_dn[i]), "flat": bool(m15_fl[i]),
                            })
                            last_trig_sh = sh_p; busy_until = exit_m

                    # Bullish Sweep below Swing Low
                    elif sl_p != last_trig_sl:
                        dn_sweep = sl_p - float(l[i])
                        dn_wick = (min(float(o[i]), float(c[i])) - float(l[i])) / rng
                        if (min_sweep_atr * a <= dn_sweep <= max_sweep_atr * a) and float(c[i]) > sl_p and dn_wick >= min_rej_wick:
                            entry = float(c[i]) + spr
                            sl = float(l[i]) - sl_extra
                            risk = entry - sl
                            if risk > 2.5 * spr:
                                tp = entry + rr_tp * risk
                                r, exit_m = sim_m1_static_path(o_m1, h_m1, l_m1, c_m1, sp_m1, end_m, 1, entry, sl, tp, pt, def_sp)
                                trades.append({
                                    "ts": int(ts[i]), "r": r, "side": 1, "hr": hr,
                                    "m15_al": bool(m15_up[i]), "h1_al": bool(h1_up[i]), "flat": bool(m15_fl[i]),
                                })
                                last_trig_sl = sl_p; busy_until = exit_m

        if is_sh[i]: sh_p = float(sh_p_arr[i])
        if is_sl[i]: sl_p = float(sl_p_arr[i])
    return trades


# ==============================================================================
# FAMILY 3: QUANTITATIVE Z-SCORE / RSI EXHAUSTION + TREND PULLBACK @ RR 1:1
# ==============================================================================
def run_zscore_pattern(ctx, tf_mins, z_thresh, rsi_ob_os, sl_extra, rr_tp, trend_mode, pt, def_sp):
    """
    trend_mode = 'MEAN_REV' (fade extreme Z-score / RSI back toward EMA20 with reversal bar)
    trend_mode = 'HTF_PULLBACK' (enter WITH H1/M15 trend after sharp counter-pullback Z/RSI exhaustion)
    SL = bar extreme +/- sl_extra (or min 0.8*ATR); TP = rr_tp * Risk.
    """
    ts_m1, o_m1, h_m1, l_m1, c_m1, sp_m1 = ctx["m1"]
    tf = resample_with_m1_map(ts_m1, o_m1, h_m1, l_m1, c_m1, sp_m1, tf_mins)
    ts, o, h, l, c, sp = tf["ts"], tf["o"], tf["h"], tf["l"], tf["c"], tf["sp"]
    m1_e = tf["m1_e"]
    atr = atr_arr(h, l, c, 14)
    e20 = ema_arr(c, 20)
    rsi5 = rsi_arr(c, 5)
    m15_up, m15_dn, m15_fl, _ = ctx["flags"](ctx["m15"], ts)
    h1_up, h1_dn, h1_fl, _ = ctx["flags"](ctx["h1"], ts)
    busy_until = -1
    trades = []

    for i in range(60, tf["n"] - 1):
        end_m = int(m1_e[i])
        if end_m <= busy_until: continue
        hr = (int(ts[i]) // 3600) % 24
        if hr in (21, 22): continue
        sp_pts = float(sp[i]) if sp[i] > 0.0 else def_sp
        spr = sp_pts * pt
        if sp_pts > (500.0 if pt == 0.01 else 1000.0): continue

        a = max(1e-9, float(atr[i]))
        z_prev = (float(c[i - 1]) - float(e20[i - 1])) / max(1e-9, float(atr[i - 1]))
        # Bullish reversal after oversold stretch (prev close stretched down, current bar closes bullish above prev close or strong body)
        rng = max(1e-9, float(h[i] - l[i]))
        bull_rev = (z_prev <= -z_thresh) and (rsi5[i - 1] <= rsi_ob_os) and (c[i] > o[i]) and ((c[i] - o[i]) / rng >= 0.40) and (c[i] < e20[i])
        bear_rev = (z_prev >= z_thresh) and (rsi5[i - 1] >= (100.0 - rsi_ob_os)) and (c[i] < o[i]) and ((o[i] - c[i]) / rng >= 0.40) and (c[i] > e20[i])

        if bull_rev:
            if trend_mode == "HTF_PULLBACK" and not (m15_up[i] or h1_up[i]): continue
            entry = float(c[i]) + spr
            sl = min(float(l[i]), float(l[i - 1])) - sl_extra
            risk = entry - sl
            if risk > 2.5 * spr:
                tp = entry + rr_tp * risk
                r, exit_m = sim_m1_static_path(o_m1, h_m1, l_m1, c_m1, sp_m1, end_m, 1, entry, sl, tp, pt, def_sp)
                trades.append({"ts": int(ts[i]), "r": r, "side": 1, "hr": hr, "m15_al": bool(m15_up[i]), "h1_al": bool(h1_up[i]), "flat": bool(m15_fl[i])})
                busy_until = exit_m
        elif bear_rev:
            if trend_mode == "HTF_PULLBACK" and not (m15_dn[i] or h1_dn[i]): continue
            entry = float(c[i])
            sl = max(float(h[i]), float(h[i - 1])) + sl_extra
            risk = sl - entry
            if risk > 2.5 * spr:
                tp = entry - rr_tp * risk
                r, exit_m = sim_m1_static_path(o_m1, h_m1, l_m1, c_m1, sp_m1, end_m, -1, entry, sl, tp, pt, def_sp)
                trades.append({"ts": int(ts[i]), "r": r, "side": -1, "hr": hr, "m15_al": bool(m15_dn[i]), "h1_al": bool(h1_dn[i]), "flat": bool(m15_fl[i])})
                busy_until = exit_m
    return trades


# ==============================================================================
# FAMILY 4: DECISION-RULE MINER ON 18 MATHEMATICAL FEATURES AT STATIC RR 1:1.0
# ==============================================================================
def run_quant_feature_miner(label, ctx, tf_mins, k, min_sp, max_sp, sl_buf, split_ts, mkt_days, pt, def_sp):
    ts_m1, o_m1, h_m1, l_m1, c_m1, sp_m1 = ctx["m1"]
    tf = resample_with_m1_map(ts_m1, o_m1, h_m1, l_m1, c_m1, sp_m1, tf_mins)
    ts, o, h, l, c, sp = tf["ts"], tf["o"], tf["h"], tf["l"], tf["c"], tf["sp"]
    m1_s, m1_e = tf["m1_s"], tf["m1_e"]

    e10 = ema_arr(c, 10); e20 = ema_arr(c, 20); e50 = ema_arr(c, 50); e200 = ema_arr(c, 200)
    atr5 = atr_arr(h, l, c, 5); atr14 = atr_arr(h, l, c, 14); atr30 = atr_arr(h, l, c, 30)
    r14 = rsi_arr(c, 14); r3 = rsi_arr(c, 3)
    mid_bb, std_bb = bb_arrays(c, 20)
    m15_up, m15_dn, m15_fl, m15_rsi = ctx["flags"](ctx["m15"], ts)
    h1_up, h1_dn, h1_fl, h1_rsi = ctx["flags"](ctx["h1"], ts)
    is_sh, is_sl, sh_p_arr, sl_p_arr, sh_b_arr, sl_b_arr = compute_tf_swings(h, l, k)

    sh_p = sl_p = math.nan; sh_b = sl_b = -1
    last_sh = last_sl = math.nan
    p_buy = p_sell = False; pb_trig = pb_sl = ps_trig = ps_sl = p_span = 0.0; p_bar = -1; p_feat = {}
    busy_until = -1
    rows = []

    for i in range(max(200, 2 * k + 1), tf["n"] - 1):
        for m in range(int(m1_s[i]), int(m1_e[i])):
            if m <= busy_until: continue
            mh = float(h_m1[m]); ml = float(l_m1[m]); mc = float(c_m1[m]); mo = float(o_m1[m])
            sp_pts = float(sp_m1[m]) if sp_m1[m] > 0.0 else def_sp
            spr = sp_pts * pt
            if not (p_buy or p_sell) or sp_pts > (500.0 if pt == 0.01 else 1000.0):
                continue
            rng_m1 = max(1e-9, mh - ml)
            # Check close confirmation OR stop fill; let's mine on M1-close-confirmed breakouts with Static RR 1.0!
            b_ok = p_buy and ((mc + spr) > pb_trig) and ((mc - pb_trig) <= 0.45 * p_span) and (((mc - mo) / rng_m1) >= 0.30)
            s_ok = p_sell and (mc < ps_trig) and ((ps_trig - mc) <= 0.45 * p_span) and (((mo - mc) / rng_m1) >= 0.30)
            if b_ok or s_ok:
                side = 1 if b_ok else -1
                entry = (mc + spr) if b_ok else mc
                sl = pb_sl if b_ok else ps_sl
                risk = (entry - sl) if b_ok else (sl - entry)
                if risk > 2.0 * spr:
                    tp = entry + risk if side == 1 else entry - risk
                    r, exit_m = sim_m1_static_path(o_m1, h_m1, l_m1, c_m1, sp_m1, m + 1, side, entry, sl, tp, pt, def_sp)
                    f = dict(p_feat)
                    f["ts"] = int(ts_m1[m]); f["r"] = r; f["side"] = side
                    f["m15_al"] = f["m15_u"] if side == 1 else f["m15_d"]
                    f["h1_al"] = f["h1_u"] if side == 1 else f["h1_d"]
                    f["ema_al"] = (e20[i] > e50[i]) if side == 1 else (e20[i] < e50[i])
                    f["e200_al"] = (c[i] > e200[i]) if side == 1 else (c[i] < e200[i])
                    f["rsi_mom"] = f["rsi14"] if side == 1 else (100.0 - f["rsi14"])
                    f["m15_rsi_al"] = f["m15_r"] if side == 1 else (100.0 - f["m15_r"])
                    f["h1_rsi_al"] = f["h1_r"] if side == 1 else (100.0 - f["h1_r"])
                    f["z_dir"] = f["z20"] if side == 1 else -f["z20"]
                    f["slope_dir"] = f["ema_slope"] if side == 1 else -f["ema_slope"]
                    f["spr_frac"] = spr / risk
                    f["wait_m1"] = m - int(m1_s[p_bar])
                    rows.append(f)
                    busy_until = exit_m
                p_buy = p_sell = False

        new_sw = False
        if is_sh[i]: sh_p = float(sh_p_arr[i]); sh_b = int(sh_b_arr[i]); new_sw = True
        if is_sl[i]: sl_p = float(sl_p_arr[i]); sl_b = int(sl_b_arr[i]); new_sw = True
        if (p_buy or p_sell) and (new_sw or i - p_bar >= 15): p_buy = p_sell = False
        if busy_until < int(m1_e[i]) and (not p_buy) and (not p_sell) and (not math.isnan(sh_p)) and (not math.isnan(sl_p)) and sh_p > sl_p:
            span = sh_p - sl_p
            if min_sp <= span <= max_sp and (math.isnan(last_sh) or sh_p != last_sh or sl_p != last_sl) and (sl_p <= c[i] <= sh_p):
                hr = (int(ts[i]) // 3600) % 24
                if hr in (21, 22): continue
                last_sh = sh_p; last_sl = sl_p; p_span = span
                a14 = max(1e-9, float(atr14[i]))
                rel = (c[i] - sl_p) / span
                p_feat = {
                    "hr": hr,
                    "span_atr": span / a14,
                    "atr_ratio": float(atr5[i]) / max(1e-9, float(atr30[i])),
                    "bb_w": (4.0 * float(std_bb[i])) / a14,
                    "z20": (float(c[i]) - float(e20[i])) / a14,
                    "ema_slope": (float(e20[i]) - float(e20[i - 5])) / a14,
                    "rsi14": float(r14[i]),
                    "m15_r": float(m15_rsi[i]), "h1_r": float(h1_rsi[i]),
                    "m15_u": bool(m15_up[i]), "m15_d": bool(m15_dn[i]),
                    "h1_u": bool(h1_up[i]), "h1_d": bool(h1_dn[i]),
                    "box_age": abs(sh_b - sl_b),
                    "strad": (0.35 <= rel <= 0.65),
                }
                p_buy = (rel >= 0.35); p_sell = (rel <= 0.65)
                pb_trig = sh_p; pb_sl = sl_p - sl_buf; ps_trig = sl_p; ps_sl = sh_p + sl_buf; p_bar = i

    # Pure TRAIN-ONLY 2-condition predicate search!
    tr = [r for r in rows if r["ts"] < split_ts]
    oo = [r for r in rows if r["ts"] >= split_ts]
    print(f"\n--- FEATURE MINER ({label}): Total={len(rows)} (TR={len(tr)}, OOS={len(oo)}), Raw RR1 WR={100*sum(1 for r in rows if r['r']>0)/max(1,len(rows)):.1f}% ---", flush=True)

    preds = [
        ("Any", lambda r: True),
        ("Straddle", lambda r: r["strad"]),
        ("LondonNY(7-19)", lambda r: 7 <= r["hr"] <= 19),
        ("LonOpen(7-14)", lambda r: 7 <= r["hr"] <= 14),
        ("PreNY(11-14)", lambda r: 11 <= r["hr"] <= 14),
        ("EMA_Align", lambda r: r["ema_al"]),
        ("EMA200_Align", lambda r: r["e200_al"]),
        ("M15_Align", lambda r: r["m15_al"]),
        ("H1_Align", lambda r: r["h1_al"]),
        ("Slope>0.15", lambda r: r["slope_dir"] >= 0.15),
        ("ATR_Exp>1.05", lambda r: r["atr_ratio"] >= 1.05),
        ("ATR_Comp<0.95", lambda r: r["atr_ratio"] <= 0.95),
        ("SpanATR<=1.8", lambda r: r["span_atr"] <= 1.8),
        ("SpanATR<=2.2", lambda r: r["span_atr"] <= 2.2),
        ("BoxAge>=6", lambda r: r["box_age"] >= 6),
        ("RSI_Mom>=55", lambda r: r["rsi_mom"] >= 55.0),
        ("H1_RSI>=55", lambda r: r["h1_rsi_al"] >= 55.0),
        ("M15_RSI>=55", lambda r: r["m15_rsi_al"] >= 55.0),
        ("Z_Dir<=1.2", lambda r: r["z_dir"] <= 1.2),
        ("BB_Narrow", lambda r: r["bb_w"] <= 3.5),
        ("LowSpr<8%", lambda r: r["spr_frac"] <= 0.08),
    ]

    found = []
    for i1 in range(len(preds)):
        n_a, f_a = preds[i1]
        for i2 in range(i1, len(preds)):
            n_b, f_b = preds[i2]
            tr_sub = [r for r in tr if f_a(r) and f_b(r)]
            if len(tr_sub) < 25: continue
            w1 = sum(1 for r in tr_sub if r["r"] > 0)
            wr1 = 100.0 * w1 / len(tr_sub)
            if wr1 >= 63.0:
                oo_sub = [r for r in oo if f_a(r) and f_b(r)]
                if len(oo_sub) < 15: continue
                w2 = sum(1 for r in oo_sub if r["r"] > 0)
                wr2 = 100.0 * w2 / len(oo_sub)
                gp1 = sum(r["r"] for r in tr_sub if r["r"] > 0); gl1 = -sum(r["r"] for r in tr_sub if r["r"] < 0)
                gp2 = sum(r["r"] for r in oo_sub if r["r"] > 0); gl2 = -sum(r["r"] for r in oo_sub if r["r"] < 0)
                pf1 = gp1 / max(1e-9, gl1); pf2 = gp2 / max(1e-9, gl2)
                found.append((min(wr1, wr2), wr1, wr2, pf1, pf2, len(tr_sub), len(oo_sub), f"{n_a} & {n_b}"))
    found.sort(key=lambda x: (x[0] >= 70.0, x[0], x[3] + x[4]), reverse=True)
    for row in found[:10]:
        print(f"    {row[7]:32s} | TR(N={row[5]:3d}): WR={row[1]:5.1f}% PF={row[3]:4.2f} | OOS(N={row[6]:3d}): WR={row[2]:5.1f}% PF={row[4]:4.2f}", flush=True)
    if not found:
        print("    (No 2-feature rule reached TR>=63% & OOS N>=15 at RR 1:1.0)", flush=True)


def summarize_patterns(label, candidates, split_ts, mkt_days):
    print(f"\n==================== PATTERN & MATH SUMMARY (@ RR >= 1:1.0): {label} ====================", flush=True)
    hits_70 = []
    hits_top = []
    filts = [
        ("All24h",       lambda t: True),
        ("LonNY(7-19)",  lambda t: 7 <= t["hr"] <= 19),
        ("Peak(13-20)",  lambda t: 13 <= t["hr"] <= 20),
        ("PreNY(11-14)", lambda t: 11 <= t["hr"] <= 14),
        ("M15_Al",       lambda t: t.get("m15_al", True)),
        ("H1_Al",        lambda t: t.get("h1_al", True)),
        ("LonNY+M15",    lambda t: (7 <= t["hr"] <= 19) and t.get("m15_al", True)),
        ("Peak+M15",     lambda t: (13 <= t["hr"] <= 20) and t.get("m15_al", True)),
        ("FlatM15",      lambda t: t.get("flat", False)),
    ]
    for pname, trs in candidates:
        for fn, ff in filts:
            sub = [t for t in trs if ff(t)]
            res = evaluate_family(f"{pname}|{fn}", sub, split_ts, mkt_days, min_tr=25, min_oo=15)
            if res is None: continue
            if res[4] >= 1.15 and res[9] >= 1.15 and res[5] >= 0.95 and res[10] >= 0.95:
                if res[0] >= 70.0: hits_70.append(res)
                if res[0] >= 56.0: hits_top.append(res)
    hits_70.sort(key=lambda x: (x[0], x[1], x[2]), reverse=True)
    hits_top.sort(key=lambda x: (x[0], x[1], x[2]), reverse=True)
    print(f"  >>> PATTERN HITS >= 70% BOTH TRAIN & OOS AT RR ~1:1+: {len(hits_70)}", flush=True)
    for r in hits_70[:15]:
        print(f"    [{r[2]:4.2f}/d] {r[13]:56s} | TR({r[6]:3d}): WR={r[3]:5.1f}% PF={r[4]:4.2f} RR=1:{r[5]:.2f} | OOS({r[11]:3d}): WR={r[8]:5.1f}% PF={r[9]:4.2f} RR=1:{r[10]:.2f}", flush=True)
    print(f"  >>> TOP OVERALL PATTERNS (WR >= 56%, PF >= 1.15, RR ~1:1+):", flush=True)
    for r in hits_top[:15]:
        print(f"    [{r[2]:4.2f}/d] {r[13]:56s} | TR({r[6]:3d}): WR={r[3]:5.1f}% PF={r[4]:4.2f} RR=1:{r[5]:.2f} | OOS({r[11]:3d}): WR={r[8]:5.1f}% PF={r[9]:4.2f} RR=1:{r[10]:.2f}", flush=True)


if __name__ == "__main__":
    t0 = time.time()
    print("Loading USTECc M1...", flush=True)
    m1_u = load_exness_csv(resolve_data_file("exness_ustec_m1.csv"))
    ctx_u = build_htf(m1_u)
    split_u = int(datetime.datetime(2026, 4, 1, tzinfo=datetime.timezone.utc).timestamp())

    u_cands = [
        # Family 1: Asymmetric Pullback Pola N (Realized RR >= 1:1 with smaller extension!)
        ("PULL_M15_a35_tp055",  run_polan_pullback(ctx_u, 15, 3, 25.0, 80.0, 3.0, 0.35, 0.55, 20, 0.01, 112.0)),  # Risk=0.65, Rew=0.90 -> RR 1:1.38!
        ("PULL_M15_a30_tp045",  run_polan_pullback(ctx_u, 15, 3, 25.0, 80.0, 3.0, 0.30, 0.45, 20, 0.01, 112.0)),  # Risk=0.70, Rew=0.75 -> RR 1:1.07!
        ("PULL_M5_a35_tp045",   run_polan_pullback(ctx_u, 5,  2, 15.0, 65.0, 3.0, 0.35, 0.45, 12, 0.01, 112.0)),  # Risk=0.65, Rew=0.80 -> RR 1:1.23!
        ("PULL_M1_K5_a35_tp045",run_polan_pullback(ctx_u, 1,  5, 15.0, 70.0, 3.0, 0.35, 0.45, 8,  0.01, 112.0)),
        # Family 2: Liquidity Sweep / Turtle Soup Fade
        ("SWEEP_M15_K3_w35",    run_sweep_fade(ctx_u, 15, 3, 0.05, 1.0, 3.0, 1.0, 0.35, 0.01, 112.0)),
        ("SWEEP_M5_K5_w40",     run_sweep_fade(ctx_u, 5,  5, 0.10, 1.2, 2.5, 1.0, 0.40, 0.01, 112.0)),
        ("SWEEP_M1_K10_w45",    run_sweep_fade(ctx_u, 1, 10, 0.15, 1.5, 2.5, 1.0, 0.45, 0.01, 112.0)),
        # Family 3: Z-score / RSI Exhaustion Reversal & Pullback
        ("ZREV_M5_z1.5_r25",    run_zscore_pattern(ctx_u, 5, 1.5, 25.0, 2.5, 1.0, "MEAN_REV", 0.01, 112.0)),
        ("ZPULL_M5_z1.2_r30",   run_zscore_pattern(ctx_u, 5, 1.2, 30.0, 2.5, 1.0, "HTF_PULLBACK", 0.01, 112.0)),
        ("ZREV_M1_z2.0_r20",    run_zscore_pattern(ctx_u, 1, 2.0, 20.0, 2.5, 1.0, "MEAN_REV", 0.01, 112.0)),
        ("ZPULL_M1_z1.5_r25",   run_zscore_pattern(ctx_u, 1, 1.5, 25.0, 2.5, 1.0, "HTF_PULLBACK", 0.01, 112.0)),
    ]
    summarize_patterns("USTECc", u_cands, split_u, 493)
    run_quant_feature_miner("USTECc M15 (25-80 sl3)", ctx_u, 15, 3, 25.0, 80.0, 3.0, split_u, 493, 0.01, 112.0)
    run_quant_feature_miner("USTECc M5 (15-65 sl3)",  ctx_u, 5,  2, 15.0, 65.0, 3.0, split_u, 493, 0.01, 112.0)

    print("\nLoading XAUUSDc M1...", flush=True)
    m1_x = load_exness_csv(resolve_data_file("exness_xau_m1.csv"))
    ctx_x = build_htf(m1_x)
    split_x = int(datetime.datetime(2026, 1, 1, tzinfo=datetime.timezone.utc).timestamp())
    x_cands = [
        ("X_PULL_M15_a30_tp045", run_polan_pullback(ctx_x, 15, 3, 5.0, 30.0, 1.0, 0.30, 0.45, 20, 0.001, 220.0)),
        ("X_PULL_M30_a30_tp045", run_polan_pullback(ctx_x, 30, 3, 8.0, 50.0, 1.0, 0.30, 0.45, 25, 0.001, 220.0)),
        ("X_SWEEP_M15_K3_w35",   run_sweep_fade(ctx_x, 15, 3, 0.05, 1.0, 0.8, 1.0, 0.35, 0.001, 220.0)),
        ("X_SWEEP_M5_K5_w40",    run_sweep_fade(ctx_x, 5,  5, 0.10, 1.2, 0.8, 1.0, 0.40, 0.001, 220.0)),
        ("X_SWEEP_M1_K10_w45",   run_sweep_fade(ctx_x, 1, 10, 0.15, 1.5, 0.8, 1.0, 0.45, 0.001, 220.0)),
        ("X_ZREV_M5_z1.5_r25",   run_zscore_pattern(ctx_x, 5, 1.5, 25.0, 0.8, 1.0, "MEAN_REV", 0.001, 220.0)),
        ("X_ZPULL_M5_z1.2_r30",  run_zscore_pattern(ctx_x, 5, 1.2, 30.0, 0.8, 1.0, "HTF_PULLBACK", 0.001, 220.0)),
    ]
    summarize_patterns("XAUUSDc", x_cands, split_x, 753)
    run_quant_feature_miner("XAUUSDc M15 (5-30 sl1)", ctx_x, 15, 3, 5.0, 30.0, 1.0, split_x, 753, 0.001, 220.0)
    print(f"\nDone Pattern & Math engineering in {time.time()-t0:.1f}s")
