import glob
import os
import re
from paths import resolve_data_file, resolve_mt5_port_dir, resolve_wine_prefix, get_mt5_login, get_mt5_server
from collections import defaultdict

report_dir = resolve_mt5_port_dir()

def analyze_report(path):
    with open(path, "r", encoding="utf-16", errors="ignore") as f:
        html = f.read()

    # Summary stats
    cells = [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", c)).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", html, re.S)]
    s = {}
    keys = ["Total Net Profit", "Profit Factor", "Balance Drawdown Maximal", "Total Trades", "Profit Trades (% of total)", "Margin Level"]
    for idx in range(len(cells) - 1):
        k = cells[idx].rstrip(":")
        if k in keys:
            s[k] = cells[idx + 1]

    # Parse Deals table for daily PnL
    daily = defaultdict(float)
    deals_section = html.split("<b>Deals</b>")[-1] if "<b>Deals</b>" in html else ""
    rows = re.findall(r"<tr[^>]*>(.*?)</tr>", deals_section, re.S)
    for r in rows:
        cols = [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", c)).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", r, re.S)]
        if len(cols) >= 11 and re.match(r"2026\.\d{2}\.\d{2}", cols[0]):
            day = cols[0].split(" ")[0]
            # Direction: out or in/out
            if "out" in cols[4]:
                # cols[10] is Profit
                try:
                    prof = float(cols[10].replace(" ", ""))
                    comm = float(cols[8].replace(" ", "")) if cols[8] else 0.0
                    swap = float(cols[9].replace(" ", "")) if cols[9] else 0.0
                    daily[day] += prof + comm + swap
                except ValueError:
                    pass

    days_total = len(daily)
    days_5k = sum(1 for v in daily.values() if v >= 450000.0) # ~Rp 5k
    days_pos = sum(1 for v in daily.values() if v > 0)
    days_neg = sum(1 for v in daily.values() if v < 0)
    avg_day = sum(daily.values()) / days_total if days_total else 0.0
    print(f"=== {os.path.basename(path)} ===")
    print(f"  Trades={s.get('Total Trades')} | WR={s.get('Profit Trades (% of total)')} | PF={s.get('Profit Factor')} | DD={s.get('Balance Drawdown Maximal')} | Net={s.get('Total Net Profit')}")
    print(f"  Active Days={days_total} | WinDays={days_pos} | LossDays={days_neg} | Hit >=Rp5k Days={days_5k} ({days_5k/days_total*100:.1f}% if active) | Avg/Day={avg_day:,.0f} IDC (Rp {avg_day/100:,.0f})" if days_total else "  No days")

import sys
pattern = sys.argv[1] if len(sys.argv) > 1 else "TesterReport_IDCM1_*.htm"
for p in sorted(glob.glob(os.path.join(report_dir, pattern))):
    analyze_report(p)
