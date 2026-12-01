import html
import os
import re
import subprocess
import time
from paths import resolve_data_file, resolve_mt5_port_dir, resolve_wine_prefix, get_mt5_login, get_mt5_server

MT5_DIR = resolve_mt5_port_dir()
SET_DIR = os.path.join(MT5_DIR, "MQL5/Profiles/Tester")
ENV = {**os.environ, "WINEPREFIX": resolve_wine_prefix(), "WINEDEBUG": "-all"}


def write_pro70_set(name, overrides):
    base = {
        "InpAutoDetect": "false",
        "InpEngineMode": "1",
        "InpFixedLot": "0.1",
        "InpKursIDR": "18000.0",
        "InpSingleTrade": "true",
        "InpMaxOpenPositions": "1",
        "InpTargetRR": "1.2",
        "InpBlueprintBE_Trail": "true",
        "InpBP_BETriggerR": "0.5",
        "InpBP_BELockR": "0.1",
        "InpBP_TrailDistR": "0.25",
        "InpSwingK": "3",
        "InpMinSpanUSD": "25.0",
        "InpMaxSpanUSD": "80.0",
        "InpBufferUSD": "2.0",
        "InpBufOnEntry": "true",
        "InpSLBufferExtra": "3.0",
        "InpAllowStraddle": "true",
        "InpStraddleOnly": "false",
        "InpTrendFilter": "0",
        "InpM1CloseConfirm": "false",
        "InpMinBreakBody": "0.35",
        "InpMaxChaseFrac": "0.5",
        "InpExpiryBars": "15",
        "InpCancelNewSwing": "true",
        "InpUseHourFilter": "true",
        "InpBlockRollover": "true",
        "InpStartHourUTC": "11",
        "InpEndHourUTC": "14",
        "InpMaxSpreadPoints": "500",
        "InpMagic": "20261127",
    }
    base.update(overrides)
    path = os.path.join(SET_DIR, f"{name}.set")
    with open(path, "w") as f:
        for k, v in base.items():
            f.write(f"{k}={v}\n")


def write_live_set(name, overrides):
    base = {
        "InpAutoDetect": "false",
        "InpEngineMode": "1",
        "InpFixedLot": "0.1",
        "InpKursIDR": "18000.0",
        "InpSingleTrade": "true",
        "InpMaxOpenPositions": "1",
        "InpSL_IDR": "20000.0",
        "InpUseBELock": "false",
        "InpBETriggerIDR": "25000.0",
        "InpBELockIDR": "20000.0",
        "InpTargetRR": "1.2",
        "InpTakeProfitIDR": "0.0",
        "InpUseTrailingTrail": "false",
        "InpTrailingIDR": "9000.0",
        "InpSwingK": "3",
        "InpMinSpanUSD": "25.0",
        "InpMaxSpanUSD": "80.0",
        "InpBufferUSD": "2.0",
        "InpBufOnEntry": "true",
        "InpAllowStraddle": "true",
        "InpExpiryBars": "15",
        "InpCancelNewSwing": "true",
        "InpUseHourFilter": "true",
        "InpBlockRollover": "true",
        "InpStartHourUTC": "11",
        "InpEndHourUTC": "14",
        "InpMaxSpreadPoints": "500",
        "InpDailyProfitUSD": "0.0",
        "InpDailyMaxLossUSD": "0.0",
        "InpMagic": "20261126",
        "InpHUDPosition": "0",
        "InpShowHUD": "false",
        "InpDrawVisualChart": "false",
        "InpBlueprintBE_Trail": "true",
        "InpBP_BETriggerR": "0.5",
        "InpBP_BELockR": "0.1",
        "InpBP_TrailDistR": "0.25",
    }
    base.update(overrides)
    path = os.path.join(SET_DIR, f"{name}.set")
    with open(path, "w") as f:
        for k, v in base.items():
            f.write(f"{k}={v}\n")


def write_ini(name, expert, symbol, period, deposit, currency, from_d, to_d):
    ini_path = os.path.join(MT5_DIR, f"run_{name}.ini")
    with open(ini_path, "w") as f:
        f.write(
            "[Common]\n"
            f"Login={get_mt5_login()}\n"
            f"Server={get_mt5_server()}\n\n"
            "[Tester]\n"
            f"Expert={expert}\n"
            f"ExpertParameters={name}.set\n"
            f"Symbol={symbol}\n"
            f"Period={period}\n"
            f"Deposit={deposit}\n"
            f"Currency={currency}\n"
            "Leverage=2000\n"
            "Model=1\n"
            "ExecutionMode=0\n"
            "Optimization=0\n"
            f"FromDate={from_d}\n"
            f"ToDate={to_d}\n"
            f"Report=TesterReport_{name}\n"
            "ReplaceReport=1\n"
            "ShutdownTerminal=1\n"
            "Visual=0\n"
        )
    return ini_path


def parse_report(name, split_date=None):
    htm = os.path.join(MT5_DIR, f"TesterReport_{name}.htm")
    with open(htm, "r", encoding="utf-16", errors="ignore") as f:
        txt = f.read()

    def get_metric(label):
        m = re.search(
            re.escape(label) + r"[^<]*</t[dh]>\s*<t[dh][^>]*><b>([^<]+)</b>", txt
        )
        return m.group(1).strip() if m else "?"

    rows = re.findall(r"<tr[^>]*>(.*?)</tr>", txt, re.S)
    in_deals = False
    outs = []
    for r in rows:
        cols = [
            re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", c))).strip()
            for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", r, re.S)
        ]
        if not cols:
            continue
        if cols[0] == "Time" and "Deal" in cols:
            in_deals = True
            continue
        if (
            in_deals
            and len(cols) >= 12
            and re.match(r"\d{4}\.\d{2}\.\d{2}", cols[0])
            and cols[4] in ("out", "out by")
        ):
            gross = float(cols[10].replace(" ", ""))
            swap = float(cols[9].replace(" ", ""))
            comm = float(cols[8].replace(" ", ""))
            outs.append((cols[0], gross + swap + comm))

    def split_stats(g):
        if not g:
            return "N=0"
        w = sum(1 for _, p in g if p > 0)
        eq = sum(1 for _, p in g if p == 0)
        gp = sum(p for _, p in g if p > 0)
        gl = -sum(p for _, p in g if p < 0)
        pf = gp / gl if gl > 0 else 99.9
        return f"N={len(g)} W={w}(eq0={eq}) WR={100*w/len(g):.1f}% PF={pf:.2f} Net={sum(p for _,p in g):+.2f}"

    tot = get_metric("Total Trades")
    prof = get_metric("Profit Trades")
    pf = get_metric("Profit Factor")
    dd = get_metric("Balance Drawdown Maximal")
    net = get_metric("Total Net Profit")

    line = f"{name:26s} | FULL: Tr={tot:4s} WR={prof:15s} PF={pf:5s} DD={dd:22s} Net={net}"
    if split_date:
        tr = [x for x in outs if x[0] < split_date]
        oos = [x for x in outs if x[0] >= split_date]
        line += f" | TR[{split_stats(tr)}] | OOS[{split_stats(oos)}]"
    else:
        r2m = [x for x in outs if x[0] >= "2026.09.21"]
        line += f" | 6M[{split_stats(outs)}] | 2M(Sep21+)[{split_stats(r2m)}]"
    print(line, flush=True)


TESTS = [
    ("P70_U_Trail_PreNY_NoExtra", "pro70", "KAFX_PolaN_Pro70_Test.ex5", "USTECc", "M15", 5000, "USD", "2025.01.02", "2026.11.24", {"InpSLBufferExtra": "0.0"}, "2026.04.01"),
    ("LiveEA_U_Trail_PreNY", "live", "KAFX_PolaN_UangJajan_EA.ex5", "USTECc", "M15", 5000, "USD", "2025.01.02", "2026.11.24", {}, "2026.04.01"),
    ("LiveEA_U_PreNY_IDC", "live", "KAFX_PolaN_UangJajan_EA.ex5", "USTECc", "M15", 10000000, "IDC", "2026.05.25", "2026.11.24", {"InpFixedLot": "0.5"}, None),
    ("P70_U_Trail_PreNY_IDC", "pro70", "KAFX_PolaN_Pro70_Test.ex5", "USTECc", "M15", 10000000, "IDC", "2026.05.25", "2026.11.24", {"InpFixedLot": "0.5"}, None),
    ("P70_U_PreNY_M1Close_IDC", "pro70", "KAFX_PolaN_Pro70_Test.ex5", "USTECc", "M15", 10000000, "IDC", "2026.05.25", "2026.11.24", {"InpFixedLot": "0.5", "InpM1CloseConfirm": "true"}, None),
    ("P70_X_M30_Trail", "pro70", "KAFX_PolaN_Pro70_Test.ex5", "XAUUSDc", "M30", 5000, "USD", "2024.01.02", "2026.11.24", {"InpMinSpanUSD": "8.0", "InpMaxSpanUSD": "50.0", "InpBufferUSD": "0.5", "InpSLBufferExtra": "1.0", "InpTrendFilter": "2", "InpMaxSpreadPoints": "1000"}, "2026.01.01"),
]

t0 = time.time()
for name, kind, expert, sym, tf, dep, cur, d1, d2, ov, sp in TESTS:
    if kind == "pro70":
        write_pro70_set(name, ov)
    else:
        write_live_set(name, ov)
    write_ini(name, expert, sym, tf, dep, cur, d1, d2)
    res = subprocess.run(
        ["wine", os.path.join(MT5_DIR, "terminal64.exe"), "/portable", f"/config:run_{name}.ini"],
        cwd=MT5_DIR,
        env=ENV,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    if res.returncode != 0:
        print(f"WARN {name} rc={res.returncode}", flush=True)
    parse_report(name, sp)

print(f"Done 6 MT5 runs in {time.time() - t0:.1f}s")
