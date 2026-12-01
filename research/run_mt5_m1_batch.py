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
        "InpBP_BETriggerR": "0.40",
        "InpBP_BELockR": "0.08",
        "InpBP_TrailDistR": "0.20",
        "InpSwingK": "5",
        "InpMinSpanUSD": "20.0",
        "InpMaxSpanUSD": "70.0",
        "InpBufferUSD": "2.0",
        "InpBufOnEntry": "true",
        "InpSLBufferExtra": "3.0",
        "InpAllowStraddle": "true",
        "InpStraddleOnly": "false",
        "InpTrendFilter": "0",
        "InpM1CloseConfirm": "false",
        "InpMinBreakBody": "0.35",
        "InpMaxChaseFrac": "0.5",
        "InpExpiryBars": "30",
        "InpCancelNewSwing": "false",
        "InpUseHourFilter": "true",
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
        "InpSwingK": "12",
        "InpMinSpanUSD": "25.0",
        "InpMaxSpanUSD": "80.0",
        "InpBufferUSD": "2.0",
        "InpBufOnEntry": "true",
        "InpAllowStraddle": "true",
        "InpExpiryBars": "45",
        "InpCancelNewSwing": "false",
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
        "InpBP_BETriggerR": "0.40",
        "InpBP_BELockR": "0.08",
        "InpBP_TrailDistR": "0.20",
    }
    base.update(overrides)
    with open(os.path.join(SET_DIR, f"{name}.set"), "w") as f:
        for k, v in base.items():
            f.write(f"{k}={v}\n")


def write_ini(name, expert, symbol, from_d, to_d):
    with open(os.path.join(MT5_DIR, f"run_{name}.ini"), "w") as f:
        f.write(
            f"[Common]\nLogin={get_mt5_login()}\nServer={get_mt5_server()}\n\n[Tester]\n"
            f"Expert={expert}\nExpertParameters={name}.set\nSymbol={symbol}\nPeriod=M1\n"
            "Deposit=5000\nCurrency=USD\nLeverage=2000\nModel=1\nExecutionMode=0\nOptimization=0\n"
            f"FromDate={from_d}\nToDate={to_d}\nReport=TesterReport_{name}\n"
            "ReplaceReport=1\nShutdownTerminal=1\nVisual=0\n"
        )


def parse_report(name, split_date):
    htm = os.path.join(MT5_DIR, f"TesterReport_{name}.htm")
    with open(htm, "r", encoding="utf-16", errors="ignore") as f:
        txt = f.read()

    def gm(lbl):
        m = re.search(re.escape(lbl) + r"[^<]*</t[dh]>\s*<t[dh][^>]*><b>([^<]+)</b>", txt)
        return m.group(1).strip() if m else "?"

    outs = []
    in_deals = False
    for r in re.findall(r"<tr[^>]*>(.*?)</tr>", txt, re.S):
        cols = [
            re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", c))).strip()
            for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", r, re.S)
        ]
        if cols and cols[0] == "Time" and "Deal" in cols:
            in_deals = True; continue
        if in_deals and len(cols) >= 12 and re.match(r"\d{4}\.\d{2}\.\d{2}", cols[0]) and cols[4] in ("out", "out by"):
            outs.append((cols[0], float(cols[10].replace(" ", "")) + float(cols[9].replace(" ", "")) + float(cols[8].replace(" ", ""))))

    def st(g):
        if not g: return "N=0"
        w = sum(1 for _, x in g if x > 0)
        eq = sum(1 for _, x in g if x == 0)
        gp = sum(x for _, x in g if x > 0)
        gl = -sum(x for _, x in g if x < 0)
        pf = gp / gl if gl > 0 else 99.9
        return f"N={len(g)} W={w}(eq0={eq}) WR={100*w/len(g):.1f}% PF={pf:.2f} Net={sum(x for _,x in g):+.2f}"

    tr = [x for x in outs if x[0] < split_date]
    oo = [x for x in outs if x[0] >= split_date]
    print(
        f"{name:24s} | FULL: Tr={gm('Total Trades'):4s} WR={gm('Profit Trades'):14s} PF={gm('Profit Factor'):5s} DD={gm('Balance Drawdown Maximal'):18s} Net={gm('Total Net Profit'):8s} | STRICT[{st(outs)}] | TR[{st(tr)}] | OOS[{st(oo)}]",
        flush=True,
    )


TESTS = [
    ("P70_U_M1_Base",         "pro70", "KAFX_PolaN_Pro70_Test.ex5",   "USTECc",  "2025.01.02", "2026.11.24", {"InpSwingK": "3", "InpMinSpanUSD": "10.0", "InpMaxSpanUSD": "35.0", "InpBufferUSD": "1.5", "InpSLBufferExtra": "0.0", "InpTargetRR": "1.5", "InpBlueprintBE_Trail": "false", "InpCancelNewSwing": "true", "InpExpiryBars": "20", "InpUseHourFilter": "false"}, "2026.04.01"),
    ("LiveEA_U_M1_K12_PreNY", "live",  "KAFX_PolaN_UangJajan_EA.ex5", "USTECc",  "2025.01.02", "2026.11.24", {}, "2026.04.01"),
    ("P70_U_M1_K12_PreNY",    "pro70", "KAFX_PolaN_Pro70_Test.ex5",   "USTECc",  "2025.01.02", "2026.11.24", {"InpSwingK": "12", "InpMinSpanUSD": "25.0", "InpMaxSpanUSD": "80.0", "InpExpiryBars": "45", "InpSLBufferExtra": "3.0"}, "2026.04.01"),
    ("P70_U_M1_K12_Strad",    "pro70", "KAFX_PolaN_Pro70_Test.ex5",   "USTECc",  "2025.01.02", "2026.11.24", {"InpSwingK": "12", "InpMinSpanUSD": "25.0", "InpMaxSpanUSD": "80.0", "InpExpiryBars": "45", "InpSLBufferExtra": "3.0", "InpStraddleOnly": "true"}, "2026.04.01"),
    ("P70_U_M1_K5_PreNY_M15", "pro70", "KAFX_PolaN_Pro70_Test.ex5",   "USTECc",  "2025.01.02", "2026.11.24", {"InpSwingK": "5", "InpMinSpanUSD": "20.0", "InpMaxSpanUSD": "70.0", "InpExpiryBars": "30", "InpSLBufferExtra": "5.0", "InpTrendFilter": "3"}, "2026.04.01"),
    ("P70_U_M1_K5_Strad_M15", "pro70", "KAFX_PolaN_Pro70_Test.ex5",   "USTECc",  "2025.01.02", "2026.11.24", {"InpSwingK": "5", "InpMinSpanUSD": "20.0", "InpMaxSpanUSD": "70.0", "InpExpiryBars": "30", "InpSLBufferExtra": "5.0", "InpTrendFilter": "3", "InpStraddleOnly": "true"}, "2026.04.01"),
    ("P70_X_M1_Base",         "pro70", "KAFX_PolaN_Pro70_Test.ex5",   "XAUUSDc", "2024.01.02", "2026.11.24", {"InpSwingK": "3", "InpMinSpanUSD": "2.0", "InpMaxSpanUSD": "10.0", "InpBufferUSD": "0.3", "InpSLBufferExtra": "0.0", "InpTargetRR": "1.5", "InpBlueprintBE_Trail": "false", "InpCancelNewSwing": "true", "InpExpiryBars": "20", "InpUseHourFilter": "false", "InpMaxSpreadPoints": "1000"}, "2026.01.01"),
    ("P70_X_M1_K8_Strad_TF4", "pro70", "KAFX_PolaN_Pro70_Test.ex5",   "XAUUSDc", "2024.01.02", "2026.11.24", {"InpSwingK": "8", "InpMinSpanUSD": "5.0", "InpMaxSpanUSD": "25.0", "InpBufferUSD": "0.5", "InpSLBufferExtra": "1.0", "InpExpiryBars": "35", "InpUseHourFilter": "false", "InpStraddleOnly": "true", "InpTrendFilter": "4", "InpMaxSpreadPoints": "1000"}, "2026.01.01"),
    ("P70_X_M1_K8_TF4_All",   "pro70", "KAFX_PolaN_Pro70_Test.ex5",   "XAUUSDc", "2024.01.02", "2026.11.24", {"InpSwingK": "8", "InpMinSpanUSD": "5.0", "InpMaxSpanUSD": "25.0", "InpBufferUSD": "0.5", "InpSLBufferExtra": "1.0", "InpExpiryBars": "35", "InpUseHourFilter": "false", "InpStraddleOnly": "false", "InpTrendFilter": "4", "InpMaxSpreadPoints": "1000"}, "2026.01.01"),
    ("P70_X_M1_K8_PreNY_M15", "pro70", "KAFX_PolaN_Pro70_Test.ex5",   "XAUUSDc", "2024.01.02", "2026.11.24", {"InpSwingK": "8", "InpMinSpanUSD": "4.0", "InpMaxSpanUSD": "18.0", "InpBufferUSD": "0.5", "InpSLBufferExtra": "0.8", "InpExpiryBars": "35", "InpStraddleOnly": "true", "InpTrendFilter": "3", "InpBP_TrailDistR": "0.18", "InpTargetRR": "1.0", "InpMaxSpreadPoints": "1000"}, "2026.01.01"),
]

t0 = time.time()
for name, kind, expert, sym, d1, d2, ov, sp in TESTS:
    if kind == "pro70": write_pro70_set(name, ov)
    else: write_live_set(name, ov)
    write_ini(name, expert, sym, d1, d2)
    subprocess.run(
        ["wine", os.path.join(MT5_DIR, "terminal64.exe"), "/portable", f"/config:run_{name}.ini"],
        cwd=MT5_DIR, env=ENV, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    parse_report(name, sp)

print(f"Done 10 MT5 M1 runs in {time.time() - t0:.1f}s")
