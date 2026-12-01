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
        "InpBP_TrailStartR": "0.0",
        "InpBP_TrailDistR": "0.20",
        "InpSwingK": "5",
        "InpMinSpanUSD": "15.0",
        "InpMaxSpanUSD": "70.0",
        "InpBufferUSD": "2.0",
        "InpBufOnEntry": "true",
        "InpSLBufferExtra": "3.0",
        "InpAllowStraddle": "true",
        "InpStraddleOnly": "false",
        "InpTrendFilter": "3",
        "InpM1CloseConfirm": "false",
        "InpMinBreakBody": "0.35",
        "InpMaxChaseFrac": "0.5",
        "InpExpiryBars": "30",
        "InpCancelNewSwing": "false",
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


def write_ini(name, sym, dep, cur, d1, d2):
    with open(os.path.join(MT5_DIR, f"run_{name}.ini"), "w") as f:
        f.write(
            f"[Common]\nLogin={get_mt5_login()}\nServer={get_mt5_server()}\n\n[Tester]\n"
            f"Expert=KAFX_PolaN_Pro70_Test.ex5\nExpertParameters={name}.set\nSymbol={sym}\nPeriod=M1\n"
            f"Deposit={dep}\nCurrency={cur}\nLeverage=2000\nModel=1\nExecutionMode=0\nOptimization=0\n"
            f"FromDate={d1}\nToDate={d2}\nReport=TesterReport_{name}\n"
            "ReplaceReport=1\nShutdownTerminal=1\nVisual=0\n"
        )


def parse_report(name, mkt_days, split_date):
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
        wins = [x for _, x in g if x > 0]
        losses = [-x for _, x in g if x < 0]
        eq = sum(1 for _, x in g if x == 0)
        gp = sum(wins); gl = sum(losses)
        pf = gp / gl if gl > 0 else 99.9
        aw = gp / len(wins) if wins else 0.0
        al = gl / len(losses) if losses else 0.0
        rrr = aw / al if al > 0 else 0.0
        return f"N={len(g)} W={len(wins)}(eq0={eq}) WR={100*len(wins)/len(g):.1f}% PF={pf:.2f} RR=1:{rrr:.2f} Net={sum(x for _,x in g):+.2f}"

    pd = len(outs) / mkt_days
    tr = [x for x in outs if x[0] < split_date]
    oo = [x for x in outs if x[0] >= split_date]
    m1 = [x for x in outs if x[0] >= "2026.10.25"]
    print(
        f"{name:30s} | [{pd:4.2f}/d] DD={gm('Balance Drawdown Maximal'):18s} | FULL[{st(outs)}] | TR[{st(tr)}] | OOS[{st(oo)}] | 30D[{st(m1)}]",
        flush=True,
    )


TESTS = [
    ("HF_U_M1_All24_M15_BE35",       "USTECc", 5000,     "USD", "2025.01.02", "2026.11.24", 493, "2026.04.01", {"InpBP_BETriggerR": "0.35", "InpBP_BELockR": "0.06", "InpBP_TrailDistR": "0.18", "InpTargetRR": "1.0"}),
    ("HF_U_M1_All24_M15_BE40",       "USTECc", 5000,     "USD", "2025.01.02", "2026.11.24", 493, "2026.04.01", {}),
    ("HF_U_M1_All24_M15_DelayTr",    "USTECc", 5000,     "USD", "2025.01.02", "2026.11.24", 493, "2026.04.01", {"InpBP_TrailStartR": "0.65", "InpBP_TrailDistR": "0.22"}),
    ("HF_U_M1_All24_TF4_Max2",       "USTECc", 5000,     "USD", "2025.01.02", "2026.11.24", 493, "2026.04.01", {"InpSingleTrade": "false", "InpMaxOpenPositions": "2", "InpTrendFilter": "4"}),
    ("HF_U_M1_Peak1320_M15_Max2",    "USTECc", 5000,     "USD", "2025.01.02", "2026.11.24", 493, "2026.04.01", {"InpSingleTrade": "false", "InpMaxOpenPositions": "2", "InpUseHourFilter": "true", "InpStartHourUTC": "13", "InpEndHourUTC": "20"}),
    ("HF_U_M1_Peak1320_Delay_Max2",  "USTECc", 5000,     "USD", "2025.01.02", "2026.11.24", 493, "2026.04.01", {"InpSingleTrade": "false", "InpMaxOpenPositions": "2", "InpUseHourFilter": "true", "InpStartHourUTC": "13", "InpEndHourUTC": "20", "InpBP_TrailStartR": "0.65", "InpBP_TrailDistR": "0.22"}),
    ("HF_U_M1_All24_M15_Max2_IDC",   "USTECc", 10000000, "IDC", "2026.09.21", "2026.11.24", 47,  "2026.10.25", {"InpFixedLot": "0.25", "InpSingleTrade": "false", "InpMaxOpenPositions": "2", "InpTrendFilter": "4"}),
]

t0 = time.time()
for name, sym, dep, cur, d1, d2, md, sp, ov in TESTS:
    write_pro70_set(name, ov)
    write_ini(name, sym, dep, cur, d1, d2)
    subprocess.run(
        ["wine", os.path.join(MT5_DIR, "terminal64.exe"), "/portable", f"/config:run_{name}.ini"],
        cwd=MT5_DIR, env=ENV, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    parse_report(name, md, sp)

print(f"Done 7 HF MT5 runs in {time.time() - t0:.1f}s")
