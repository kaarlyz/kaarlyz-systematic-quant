import html
import os
import re
import subprocess
import time
from paths import resolve_data_file, resolve_mt5_port_dir, resolve_wine_prefix, get_mt5_login, get_mt5_server

MT5_DIR = resolve_mt5_port_dir()
SET_DIR = os.path.join(MT5_DIR, "MQL5/Profiles/Tester")
ENV = {**os.environ, "WINEPREFIX": resolve_wine_prefix(), "WINEDEBUG": "-all"}


def write_set(name, overrides):
    base = {
        "InpAutoDetect": "false",
        "InpEngineMode": "1",
        "InpFixedLot": "0.1",
        "InpKursIDR": "18000.0",
        "InpSingleTrade": "true",
        "InpMaxOpenPositions": "1",
        "InpTargetRR": "0.80",
        "InpBlueprintBE_Trail": "true",
        "InpBP_BETriggerR": "0.40",
        "InpBP_BELockR": "0.12",
        "InpBP_TrailStartR": "0.0",
        "InpBP_TrailDistR": "0.0",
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
        "InpUseHourFilter": "false",
        "InpBlockRollover": "true",
        "InpStartHourUTC": "11",
        "InpEndHourUTC": "14",
        "InpMaxSpreadPoints": "500",
        "InpMagic": "20261127",
    }
    base.update(overrides)
    with open(os.path.join(SET_DIR, f"{name}.set"), "w") as f:
        for k, v in base.items():
            f.write(f"{k}={v}\n")


def write_ini(name, sym, tf, d1, d2):
    with open(os.path.join(MT5_DIR, f"run_{name}.ini"), "w") as f:
        f.write(
            f"[Common]\nLogin={get_mt5_login()}\nServer={get_mt5_server()}\n\n[Tester]\n"
            f"Expert=KAFX_PolaN_Pro70_Test.ex5\nExpertParameters={name}.set\nSymbol={sym}\nPeriod={tf}\n"
            "Deposit=5000\nCurrency=USD\nLeverage=2000\nModel=1\nExecutionMode=0\nOptimization=0\n"
            f"FromDate={d1}\nToDate={d2}\nReport=TesterReport_{name}\nReplaceReport=1\nShutdownTerminal=1\nVisual=0\n"
        )


def parse_report(name, mkt_days, split_date):
    htm = os.path.join(MT5_DIR, f"TesterReport_{name}.htm")
    with open(htm, "r", encoding="utf-16", errors="ignore") as f:
        txt = f.read()
    m = re.search(r"Balance Drawdown Maximal[^<]*</t[dh]>\s*<t[dh][^>]*><b>([^<]+)</b>", txt)
    dd = m.group(1).strip() if m else "?"
    outs = []
    in_deals = False
    for r in re.findall(r"<tr[^>]*>(.*?)</tr>", txt, re.S):
        cols = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", c))).strip() for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", r, re.S)]
        if cols and cols[0] == "Time" and "Deal" in cols:
            in_deals = True; continue
        if in_deals and len(cols) >= 12 and re.match(r"\d{4}\.\d{2}\.\d{2}", cols[0]) and cols[4] in ("out", "out by"):
            outs.append((cols[0], float(cols[10].replace(" ", "")) + float(cols[9].replace(" ", "")) + float(cols[8].replace(" ", ""))))

    def st(g):
        if not g: return "N=0"
        wins = [x for _, x in g if x > 0]
        losses = [-x for _, x in g if x < 0]
        eq = sum(1 for _, x in g if x == 0)
        gp = sum(wins); gl = sum(losses)
        pf = gp / gl if gl > 0 else 99.9
        rrr = (gp / len(wins)) / (gl / len(losses)) if wins and losses else 0.0
        return f"N={len(g)} W={len(wins)}(eq0={eq}) WR={100*len(wins)/len(g):.1f}% PF={pf:.2f} RR=1:{rrr:.2f} Net={sum(x for _,x in g):+.2f}"

    tr = [x for x in outs if x[0] < split_date]
    oo = [x for x in outs if x[0] >= split_date]
    m1 = [x for x in outs if x[0] >= "2026.10.25"]
    print(f"{name:29s} | [{len(outs)/mkt_days:4.2f}/d] DD={dd:17s} | FULL[{st(outs)}] | TR[{st(tr)}] | OOS[{st(oo)}] | 30D[{st(m1)}]", flush=True)


TESTS = [
    ("NT_U_M1_Peak_TF4_BE35_TP08", "USTECc", "M1", "2025.01.02", "2026.11.24", 493, "2026.04.01", {"InpSingleTrade": "false", "InpMaxOpenPositions": "2", "InpSwingK": "5", "InpMinSpanUSD": "15.0", "InpMaxSpanUSD": "70.0", "InpExpiryBars": "30", "InpCancelNewSwing": "false", "InpUseHourFilter": "true", "InpStartHourUTC": "13", "InpEndHourUTC": "20", "InpTrendFilter": "4", "InpBP_BETriggerR": "0.35", "InpBP_BELockR": "0.12", "InpTargetRR": "0.80"}),
    ("NT_U_M1_Peak_TF4_BE40_TP10", "USTECc", "M1", "2025.01.02", "2026.11.24", 493, "2026.04.01", {"InpSingleTrade": "false", "InpMaxOpenPositions": "2", "InpSwingK": "5", "InpMinSpanUSD": "15.0", "InpMaxSpanUSD": "70.0", "InpExpiryBars": "30", "InpCancelNewSwing": "false", "InpUseHourFilter": "true", "InpStartHourUTC": "13", "InpEndHourUTC": "20", "InpTrendFilter": "4", "InpBP_BETriggerR": "0.40", "InpBP_BELockR": "0.12", "InpTargetRR": "1.00"}),
    ("NT_U_M1_All24_TF4_BE35_TP08","USTECc", "M1", "2025.01.02", "2026.11.24", 493, "2026.04.01", {"InpSingleTrade": "false", "InpMaxOpenPositions": "2", "InpSwingK": "5", "InpMinSpanUSD": "15.0", "InpMaxSpanUSD": "70.0", "InpExpiryBars": "30", "InpCancelNewSwing": "false", "InpUseHourFilter": "false", "InpTrendFilter": "4", "InpBP_BETriggerR": "0.35", "InpBP_BELockR": "0.12", "InpTargetRR": "0.80"}),
    ("NT_U_M1_Peak_TF4_PureSt06",  "USTECc", "M1", "2025.01.02", "2026.11.24", 493, "2026.04.01", {"InpSingleTrade": "false", "InpMaxOpenPositions": "2", "InpSwingK": "5", "InpMinSpanUSD": "15.0", "InpMaxSpanUSD": "70.0", "InpExpiryBars": "30", "InpCancelNewSwing": "false", "InpUseHourFilter": "true", "InpStartHourUTC": "13", "InpEndHourUTC": "20", "InpTrendFilter": "4", "InpBlueprintBE_Trail": "false", "InpTargetRR": "0.60"}),
    ("NT_U_M1_Peak_M15_BE35_TP08", "USTECc", "M1", "2025.01.02", "2026.11.24", 493, "2026.04.01", {"InpSingleTrade": "false", "InpMaxOpenPositions": "2", "InpSwingK": "5", "InpMinSpanUSD": "15.0", "InpMaxSpanUSD": "70.0", "InpExpiryBars": "30", "InpCancelNewSwing": "false", "InpUseHourFilter": "true", "InpStartHourUTC": "13", "InpEndHourUTC": "20", "InpTrendFilter": "3", "InpBP_BETriggerR": "0.35", "InpBP_BELockR": "0.12", "InpTargetRR": "0.80"}),
    ("NT_U_M15_All24_BE40_TP08",   "USTECc", "M15","2025.01.02", "2026.11.24", 493, "2026.04.01", {"InpBP_BETriggerR": "0.40", "InpBP_BELockR": "0.12", "InpTargetRR": "0.80"}),
    ("NT_U_M15_PreNY_BE45_TP10",   "USTECc", "M15","2025.01.02", "2026.11.24", 493, "2026.04.01", {"InpUseHourFilter": "true", "InpStartHourUTC": "11", "InpEndHourUTC": "14", "InpBP_BETriggerR": "0.45", "InpBP_BELockR": "0.12", "InpTargetRR": "1.00"}),
    ("NT_U_M15_LonNY_Str_St06",    "USTECc", "M15","2025.01.02", "2026.11.24", 493, "2026.04.01", {"InpUseHourFilter": "true", "InpStartHourUTC": "7", "InpEndHourUTC": "19", "InpStraddleOnly": "true", "InpBlueprintBE_Trail": "false", "InpTargetRR": "0.60"}),
    ("NT_U_M15_PreNY_PureSt05",    "USTECc", "M15","2025.01.02", "2026.11.24", 493, "2026.04.01", {"InpUseHourFilter": "true", "InpStartHourUTC": "11", "InpEndHourUTC": "14", "InpBlueprintBE_Trail": "false", "InpTargetRR": "0.50"}),
    ("NT_X_M1_Peak_Str_BE40_TP08", "XAUUSDc","M1", "2024.01.02", "2026.11.24", 753, "2026.01.01", {"InpSingleTrade": "false", "InpMaxOpenPositions": "2", "InpSwingK": "8", "InpMinSpanUSD": "5.0", "InpMaxSpanUSD": "25.0", "InpBufferUSD": "0.5", "InpSLBufferExtra": "1.0", "InpExpiryBars": "35", "InpCancelNewSwing": "false", "InpStraddleOnly": "true", "InpTrendFilter": "3", "InpUseHourFilter": "true", "InpStartHourUTC": "13", "InpEndHourUTC": "20", "InpBP_BETriggerR": "0.40", "InpBP_BELockR": "0.12", "InpTargetRR": "0.80", "InpMaxSpreadPoints": "1000"}),
    ("NT_X_M30_PreNY_BE45_TP10",   "XAUUSDc","M30","2024.01.02", "2026.11.24", 753, "2026.01.01", {"InpMinSpanUSD": "8.0", "InpMaxSpanUSD": "50.0", "InpBufferUSD": "0.5", "InpSLBufferExtra": "1.0", "InpTrendFilter": "2", "InpUseHourFilter": "true", "InpStartHourUTC": "11", "InpEndHourUTC": "14", "InpBP_BETriggerR": "0.45", "InpBP_BELockR": "0.12", "InpTargetRR": "1.00", "InpMaxSpreadPoints": "1000"}),
]

t0 = time.time()
for name, sym, tf, d1, d2, md, sp, ov in TESTS:
    write_set(name, ov)
    write_ini(name, sym, tf, d1, d2)
    subprocess.run(
        ["wine", os.path.join(MT5_DIR, "terminal64.exe"), "/portable", f"/config:run_{name}.ini"],
        cwd=MT5_DIR, env=ENV, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    parse_report(name, md, sp)

print(f"Done 11 No-Trailing MT5 runs in {time.time() - t0:.1f}s")
