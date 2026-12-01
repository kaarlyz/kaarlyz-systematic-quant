import datetime
import time
from paths import resolve_data_file, resolve_mt5_port_dir, resolve_wine_prefix, get_mt5_login, get_mt5_server
from discover_70wr import load_exness_csv
from research_scalp_deep import prepare_ctx, sim_tf, scalp_stats
from research_scalp_pareto import sim_m1_concurrent


def scan_no_trail(label, datasets, mkt_days, split_ts):
    print(f"\n==================== NO-TRAILING DISCOVERY: {label} ====================", flush=True)

    pure_static = [
        ("STATIC_0.50", {"kind": "STATIC", "rr": 0.50}),
        ("STATIC_0.60", {"kind": "STATIC", "rr": 0.60}),
        ("STATIC_0.70", {"kind": "STATIC", "rr": 0.70}),
        ("STATIC_0.80", {"kind": "STATIC", "rr": 0.80}),
        ("STATIC_1.00", {"kind": "STATIC", "rr": 1.00}),
        ("STATIC_1.20", {"kind": "STATIC", "rr": 1.20}),
    ]
    be_only = [
        ("BE0.40->0.12_TP0.80", {"kind": "BE_STATIC", "rr": 0.80, "be_trig": 0.40, "be_lock": 0.12}),
        ("BE0.45->0.12_TP0.80", {"kind": "BE_STATIC", "rr": 0.80, "be_trig": 0.45, "be_lock": 0.12}),
        ("BE0.45->0.12_TP1.00", {"kind": "BE_STATIC", "rr": 1.00, "be_trig": 0.45, "be_lock": 0.12}),
        ("BE0.50->0.15_TP1.00", {"kind": "BE_STATIC", "rr": 1.00, "be_trig": 0.50, "be_lock": 0.15}),
        ("BE0.50->0.15_TP1.20", {"kind": "BE_STATIC", "rr": 1.20, "be_trig": 0.50, "be_lock": 0.15}),
        ("BE0.55->0.15_TP1.20", {"kind": "BE_STATIC", "rr": 1.20, "be_trig": 0.55, "be_lock": 0.15}),
    ]

    sess = [
        ("All24h",       lambda t: True),
        ("Peak(13-20)",  lambda t: 13 <= t["hour"] <= 20),
        ("PreNY(11-14)", lambda t: 11 <= t["hour"] <= 14),
        ("LonOpen(7-14)",lambda t: 7 <= t["hour"] <= 14),
        ("Lon+NY(7-19)", lambda t: 7 <= t["hour"] <= 19),
    ]
    filts = [
        ("Any",       lambda t: True),
        ("M5",        lambda t: (t["side"] == 1 and t["m5_up"]) or (t["side"] == -1 and t["m5_dn"])),
        ("M15",       lambda t: (t["side"] == 1 and t["m15_up"]) or (t["side"] == -1 and t["m15_dn"])),
        ("H1",        lambda t: (t["side"] == 1 and t["h1_up"]) or (t["side"] == -1 and t["h1_dn"])),
        ("M15+H1",    lambda t: (t["side"] == 1 and t["m15_up"] and t["h1_up"]) or (t["side"] == -1 and t["m15_dn"] and t["h1_dn"])),
        ("Strad",     lambda t: t["routing"] == "STRADDLE"),
        ("Strad+M15", lambda t: t["routing"] == "STRADDLE" and ((t["side"] == 1 and t["m15_up"]) or (t["side"] == -1 and t["m15_dn"]))),
    ]

    for grp_name, rules in [("PURE STATIC (NO BE, NO TRAIL)", pure_static), ("BE-LOCK ONLY + STATIC TP (NO TRAIL)", be_only)]:
        hits = []
        near = []
        for cname, trs in datasets:
            tr_all = [t for t in trs if t["setup_ts"] < split_ts]
            oo_all = [t for t in trs if t["setup_ts"] >= split_ts]
            for sn, sf in sess:
                ts1 = [t for t in tr_all if sf(t)]
                ts2 = [t for t in oo_all if sf(t)]
                for fn, ff in filts:
                    f1 = [t for t in ts1 if ff(t)]
                    f2 = [t for t in ts2 if ff(t)]
                    if len(f1) < 50 or len(f2) < 25:
                        continue
                    pd = (len(f1) + len(f2)) / mkt_days
                    for en, er in rules:
                        n1, _, wr1, pf1, rr1, net1 = scalp_stats(f1, er)
                        n2, _, wr2, pf2, rr2, net2 = scalp_stats(f2, er)
                        if pf1 >= 1.15 and pf2 >= 1.15:
                            row = (pd, min(wr1, wr2), min(pf1, pf2), wr1, pf1, rr1, n1, net1, wr2, pf2, rr2, n2, net2, f"{cname}|{sn}|{fn}|{en}")
                            if wr1 >= 70.0 and wr2 >= 70.0:
                                hits.append(row)
                            elif wr1 >= 65.0 and wr2 >= 65.0:
                                near.append(row)

        hits.sort(key=lambda x: (x[0] >= 2.0, x[2], x[0], x[1]), reverse=True)
        near.sort(key=lambda x: (x[1], x[2], x[0]), reverse=True)
        print(f"\n  >>> [{grp_name}] >=70% BOTH TRAIN & OOS (PF>=1.15): {len(hits)}", flush=True)
        for r in hits[:15]:
            print(f"    [{r[0]:4.2f}/d] {r[13]:64s} | TR({r[6]:4d}): WR={r[3]:5.1f}% PF={r[4]:4.2f} RR=1:{r[5]:.2f} Net={r[7]:+5.1f}R | OOS({r[11]:4d}): WR={r[8]:5.1f}% PF={r[9]:4.2f} RR=1:{r[10]:.2f} Net={r[12]:+5.1f}R", flush=True)
        if not hits and near:
            print(f"  >>> [{grp_name}] (0 hit >=70%; TOP 65-69.9% Both):", flush=True)
            for r in near[:8]:
                print(f"    [{r[0]:4.2f}/d] {r[13]:64s} | TR({r[6]:4d}): WR={r[3]:5.1f}% PF={r[4]:4.2f} RR=1:{r[5]:.2f} Net={r[7]:+5.1f}R | OOS({r[11]:4d}): WR={r[8]:5.1f}% PF={r[9]:4.2f} RR=1:{r[10]:.2f} Net={r[12]:+5.1f}R", flush=True)
        elif hits and any(x[0] >= 3.0 for x in near):
            hf_near = [x for x in near if x[0] >= 3.0]
            print(f"  >>> [{grp_name}] High-Freq (3+/d) 65-69.9%:", flush=True)
            for r in hf_near[:6]:
                print(f"    [{r[0]:4.2f}/d] {r[13]:64s} | TR({r[6]:4d}): WR={r[3]:5.1f}% PF={r[4]:4.2f} RR=1:{r[5]:.2f} Net={r[7]:+5.1f}R | OOS({r[11]:4d}): WR={r[8]:5.1f}% PF={r[9]:4.2f} RR=1:{r[10]:.2f} Net={r[12]:+5.1f}R", flush=True)


if __name__ == "__main__":
    t0 = time.time()
    print("Loading USTECc M1...", flush=True)
    m1_u = load_exness_csv(resolve_data_file("exness_ustec_m1.csv"))
    ctx_u = prepare_ctx(m1_u)
    split_u = int(datetime.datetime(2026, 4, 1, tzinfo=datetime.timezone.utc).timestamp())
    u_ds = [
        ("M1_K5_15-70_sl3_MaxO1",  sim_tf(ctx_u, 1, 5, 15.0, 70.0, 2.0, 3.0, False, 30, point_val=0.01, default_spread_pts=112.0)),
        ("M1_K5_15-70_sl3_MaxO2",  sim_m1_concurrent(ctx_u, 5, 15.0, 70.0, 2.0, 3.0, max_open=2, expiry_bars=30)),
        ("M1_K12_25-80_sl3_MaxO1", sim_tf(ctx_u, 1, 12, 25.0, 80.0, 2.0, 3.0, False, 45, point_val=0.01, default_spread_pts=112.0)),
        ("M5_K2_15-65_sl3_NoCan",  sim_tf(ctx_u, 5, 2, 15.0, 65.0, 2.0, 3.0, False, 15, point_val=0.01, default_spread_pts=112.0)),
        ("M15_K3_25-80_sl3_STOP",  sim_tf(ctx_u, 15, 3, 25.0, 80.0, 2.0, 3.0, True,  15, point_val=0.01, default_spread_pts=112.0)),
    ]
    scan_no_trail("USTECc (M1/M5/M15)", u_ds, 493, split_u)

    print("\nLoading XAUUSDc M1...", flush=True)
    m1_x = load_exness_csv(resolve_data_file("exness_xau_m1.csv"))
    ctx_x = prepare_ctx(m1_x)
    split_x = int(datetime.datetime(2026, 1, 1, tzinfo=datetime.timezone.utc).timestamp())
    x_ds = [
        ("X_M1_K8_5-25_sl1_MaxO1",  sim_tf(ctx_x, 1, 8, 5.0, 25.0, 0.5, 1.0, False, 35, point_val=0.001, default_spread_pts=220.0, max_spread_pts=1000.0)),
        ("X_M1_K8_5-25_sl1_MaxO2",  sim_m1_concurrent(ctx_x, 8, 5.0, 25.0, 0.5, 1.0, max_open=2, expiry_bars=35, point_val=0.001, default_spread_pts=220.0, max_spread_pts=1000.0)),
        ("X_M15_K3_5-30_sl1_STOP",  sim_tf(ctx_x, 15, 3, 5.0, 30.0, 0.5, 1.0, True, 15, point_val=0.001, default_spread_pts=220.0, max_spread_pts=1000.0)),
        ("X_M30_K3_8-50_sl1_STOP",  sim_tf(ctx_x, 30, 3, 8.0, 50.0, 0.5, 1.0, True, 15, point_val=0.001, default_spread_pts=220.0, max_spread_pts=1000.0)),
    ]
    scan_no_trail("XAUUSDc (M1/M15/M30)", x_ds, 753, split_x)
    print(f"\nDone No-Trailing scan in {time.time()-t0:.1f}s")
