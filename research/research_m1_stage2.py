import datetime
import time
from paths import resolve_data_file, resolve_mt5_port_dir, resolve_wine_prefix, get_mt5_login, get_mt5_server
from discover_70wr import load_exness_csv, compute_tf_swings, eval_exit_rule, summarize
from research_m1_70wr import prepare_m1_context, sim_m1


def run_stage2(label, ctx, sw_map, configs, split_ts, pt, def_sp, max_sp_pts, min_tr=50, min_oo=25):
    print(f"\n==================== STAGE 2: {label} ====================", flush=True)
    exits = [
        ("Trail0.40/0.18 TP1.0", lambda t: eval_exit_rule(t, "TRAIL", rr=1.0, be_trig=0.40, be_lock=0.08, tr_trig=0.40, tr_dist=0.18)),
        ("Trail0.40/0.20 TP1.2", lambda t: eval_exit_rule(t, "TRAIL", rr=1.2, be_trig=0.40, be_lock=0.08, tr_trig=0.40, tr_dist=0.20)),
        ("Trail0.45/0.20 TP1.2", lambda t: eval_exit_rule(t, "TRAIL", rr=1.2, be_trig=0.45, be_lock=0.10, tr_trig=0.45, tr_dist=0.20)),
        ("Trail0.50/0.20 TP1.2", lambda t: eval_exit_rule(t, "TRAIL", rr=1.2, be_trig=0.50, be_lock=0.10, tr_trig=0.50, tr_dist=0.20)),
        ("Trail0.50/0.25 TP1.2", lambda t: eval_exit_rule(t, "TRAIL", rr=1.2, be_trig=0.50, be_lock=0.10, tr_trig=0.50, tr_dist=0.25)),
        ("BE0.45->0.10 TP1.0",   lambda t: eval_exit_rule(t, "BE_STATIC", rr=1.0, be_trig=0.45, be_lock=0.10)),
    ]
    filts = [
        ("All24h",           lambda t: True),
        ("PreNY(11-14)",     lambda t: 11 <= t["hour"] <= 14),
        ("LonOpen(7-14)",    lambda t: 7 <= t["hour"] <= 14),
        ("Lon+NY(7-19)",     lambda t: 7 <= t["hour"] <= 19),
        ("NYOpen+Cash(12-19)", lambda t: 12 <= t["hour"] <= 19),
        ("M5_Align",         lambda t: (t["side"] == 1 and t["m5_up"]) or (t["side"] == -1 and t["m5_dn"])),
        ("M15_Align",        lambda t: (t["side"] == 1 and t["m15_up"]) or (t["side"] == -1 and t["m15_dn"])),
        ("H1_Align",         lambda t: (t["side"] == 1 and t["h1_up"]) or (t["side"] == -1 and t["h1_dn"])),
        ("M15+H1_Align",     lambda t: (t["side"] == 1 and t["m15_up"] and t["h1_up"]) or (t["side"] == -1 and t["m15_dn"] and t["h1_dn"])),
        ("PreNY+M15",        lambda t: (11 <= t["hour"] <= 14) and ((t["side"] == 1 and t["m15_up"]) or (t["side"] == -1 and t["m15_dn"]))),
        ("PreNY+H1",         lambda t: (11 <= t["hour"] <= 14) and ((t["side"] == 1 and t["h1_up"]) or (t["side"] == -1 and t["h1_dn"]))),
        ("PreNY+M15H1",      lambda t: (11 <= t["hour"] <= 14) and ((t["side"] == 1 and t["m15_up"] and t["h1_up"]) or (t["side"] == -1 and t["m15_dn"] and t["h1_dn"]))),
        ("LonOpen+M15",      lambda t: (7 <= t["hour"] <= 14) and ((t["side"] == 1 and t["m15_up"]) or (t["side"] == -1 and t["m15_dn"]))),
        ("LonOpen+H1",       lambda t: (7 <= t["hour"] <= 14) and ((t["side"] == 1 and t["h1_up"]) or (t["side"] == -1 and t["h1_dn"]))),
        ("LonOpen+M15H1",    lambda t: (7 <= t["hour"] <= 14) and ((t["side"] == 1 and t["m15_up"] and t["h1_up"]) or (t["side"] == -1 and t["m15_dn"] and t["h1_dn"]))),
        ("LonNY+M15",        lambda t: (7 <= t["hour"] <= 19) and ((t["side"] == 1 and t["m15_up"]) or (t["side"] == -1 and t["m15_dn"]))),
        ("LonNY+H1",         lambda t: (7 <= t["hour"] <= 19) and ((t["side"] == 1 and t["h1_up"]) or (t["side"] == -1 and t["h1_dn"]))),
        ("LonNY+M15H1",      lambda t: (7 <= t["hour"] <= 19) and ((t["side"] == 1 and t["m15_up"] and t["h1_up"]) or (t["side"] == -1 and t["m15_dn"] and t["h1_dn"]))),
        ("Strad+PreNY",      lambda t: t["routing"] == "STRADDLE" and (11 <= t["hour"] <= 14)),
        ("Strad+M15H1",      lambda t: t["routing"] == "STRADDLE" and ((t["side"] == 1 and t["m15_up"] and t["h1_up"]) or (t["side"] == -1 and t["m15_dn"] and t["h1_dn"]))),
        ("PreNY+Strad+M15",  lambda t: (11 <= t["hour"] <= 14) and t["routing"] == "STRADDLE" and ((t["side"] == 1 and t["m15_up"]) or (t["side"] == -1 and t["m15_dn"]))),
    ]

    hits = []
    near = []
    for cname, k, mn, mx, eb, slb, emode, cns, expb in configs:
        trs = sim_m1(
            ctx, sw_map[k], mn, mx, eb, slb,
            entry_mode=emode, cancel_new_swing=cns, expiry_bars=expb,
            point_val=pt, default_spread_pts=def_sp, max_spread_pts=max_sp_pts,
        )
        tr_all = [t for t in trs if t["setup_ts"] < split_ts]
        oo_all = [t for t in trs if t["setup_ts"] >= split_ts]
        for fname, ffn in filts:
            tr_f = [t for t in tr_all if ffn(t)]
            oo_f = [t for t in oo_all if ffn(t)]
            if len(tr_f) < min_tr or len(oo_f) < min_oo:
                continue
            for ename, efn in exits:
                n1, _, wr1, pf1, net1 = summarize(tr_f, efn)
                n2, _, wr2, pf2, net2 = summarize(oo_f, efn)
                if pf1 >= 1.20 and pf2 >= 1.20 and wr1 >= 68.0 and wr2 >= 68.0:
                    row = (min(wr1, wr2), wr2, pf2, n2, net2, wr1, pf1, n1, net1, f"{cname}|{fname}|{ename}")
                    if wr1 >= 70.0 and wr2 >= 70.0:
                        hits.append(row)
                    else:
                        near.append(row)

    hits.sort(key=lambda x: (x[2] >= 1.25, x[0], x[2], x[3]), reverse=True)
    near.sort(key=lambda x: (x[0], x[2], x[3]), reverse=True)
    print(f"  >>> HITS >= 70% BOTH TRAIN & OOS (N_tr>={min_tr}, N_oo>={min_oo}, PF>=1.20): {len(hits)}", flush=True)
    for r in hits[:20]:
        print(f"    {r[9]:68s} | TR(N={r[7]:3d}): WR={r[5]:5.1f}% PF={r[6]:4.2f} Net={r[8]:+5.1f}R | OOS(N={r[3]:3d}): WR={r[1]:5.1f}% PF={r[2]:4.2f} Net={r[4]:+5.1f}R", flush=True)
    if near:
        print(f"  >>> TOP NEAR-70% (68-69.9% Both):", flush=True)
        for r in near[:8]:
            print(f"    {r[9]:68s} | TR(N={r[7]:3d}): WR={r[5]:5.1f}% PF={r[6]:4.2f} Net={r[8]:+5.1f}R | OOS(N={r[3]:3d}): WR={r[1]:5.1f}% PF={r[2]:4.2f} Net={r[4]:+5.1f}R", flush=True)


if __name__ == "__main__":
    t0 = time.time()
    m1_u = load_exness_csv(resolve_data_file("exness_ustec_m1.csv"))
    ctx_u = prepare_m1_context(m1_u)
    sw_u = {k: compute_tf_swings(ctx_u["h"], ctx_u["l"], k) for k in (5, 8, 10, 12)}
    split_u = int(datetime.datetime(2026, 4, 1, tzinfo=datetime.timezone.utc).timestamp())
    u_cfgs = [
        ("K5_20-70_eb2_sl3_NoCan",  5, 20.0, 70.0, 2.0, 3.0, "STOP", False, 30),
        ("K5_20-70_eb2_sl5_NoCan",  5, 20.0, 70.0, 2.0, 5.0, "STOP", False, 30),
        ("K8_15-60_eb2_sl0_NoCan",  8, 15.0, 60.0, 2.0, 0.0, "STOP", False, 30),
        ("K8_15-60_eb2_sl3_NoCan",  8, 15.0, 60.0, 2.0, 3.0, "STOP", False, 30),
        ("K8_25-80_eb2_sl3_NoCan",  8, 25.0, 80.0, 2.0, 3.0, "STOP", False, 35),
        ("K8_25-80_eb2_sl0_STOP",   8, 25.0, 80.0, 2.0, 0.0, "STOP", True,  35),
        ("K10_20-75_eb2_sl3_NoCan", 10, 20.0, 75.0, 2.0, 3.0, "STOP", False, 40),
        ("K12_25-80_eb2_sl3_NoCan", 12, 25.0, 80.0, 2.0, 3.0, "STOP", False, 45),
        ("K8_20-70_eb2_sl3_M1CL",   8, 20.0, 70.0, 2.0, 3.0, "M1_CLOSE_BODY", False, 35),
    ]
    run_stage2("USTECc M1 (Train Jan25-Mar26 / OOS Apr26-Nov26)", ctx_u, sw_u, u_cfgs, split_u, 0.01, 112.0, 500.0, min_tr=50, min_oo=25)

    m1_x = load_exness_csv(resolve_data_file("exness_xau_m1.csv"))
    ctx_x = prepare_m1_context(m1_x)
    sw_x = {k: compute_tf_swings(ctx_x["h"], ctx_x["l"], k) for k in (5, 8, 10, 12)}
    split_x = int(datetime.datetime(2026, 1, 1, tzinfo=datetime.timezone.utc).timestamp())
    x_cfgs = [
        ("K5_4-18_eb0.4_sl0.8_NoCan",  5, 4.0, 18.0, 0.4, 0.8, "STOP", False, 30),
        ("K5_5-20_eb0.5_sl1.0_NoCan",  5, 5.0, 20.0, 0.5, 1.0, "STOP", False, 30),
        ("K8_4-18_eb0.5_sl0.8_NoCan",  8, 4.0, 18.0, 0.5, 0.8, "STOP", False, 35),
        ("K8_5-25_eb0.5_sl1.0_NoCan",  8, 5.0, 25.0, 0.5, 1.0, "STOP", False, 35),
        ("K8_5-25_eb0.5_sl0_STOP",     8, 5.0, 25.0, 0.5, 0.0, "STOP", True,  35),
        ("K10_5-25_eb0.5_sl1.0_NoCan", 10, 5.0, 25.0, 0.5, 1.0, "STOP", False, 40),
        ("K12_6-30_eb0.5_sl1.2_NoCan", 12, 6.0, 30.0, 0.5, 1.2, "STOP", False, 45),
        ("K8_5-25_eb0.5_sl1.0_M1CL",   8, 5.0, 25.0, 0.5, 1.0, "M1_CLOSE_BODY", False, 35),
    ]
    run_stage2("XAUUSDc M1 (Train 2024-2025 / OOS 2026)", ctx_x, sw_x, x_cfgs, split_x, 0.001, 220.0, 1000.0, min_tr=50, min_oo=25)
    print(f"Done Stage 2 in {time.time()-t0:.1f}s")
