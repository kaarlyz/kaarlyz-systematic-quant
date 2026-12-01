import glob
import os
import re
from paths import resolve_data_file, resolve_mt5_port_dir, resolve_wine_prefix, get_mt5_login, get_mt5_server

report_dir = resolve_mt5_port_dir()
files = sorted(glob.glob(os.path.join(report_dir, "TesterReport_NAS100_*.htm")))

keys = [
    "Bars", "Ticks", "Total Net Profit", "Gross Profit", "Gross Loss",
    "Profit Factor", "Expected Payoff", "Recovery Factor", "Sharpe Ratio",
    "Balance Drawdown Maximal", "Equity Drawdown Maximal",
    "Total Trades", "Short Trades (won %)", "Long Trades (won %)",
    "Profit Trades (% of total)", "Loss Trades (% of total)",
    "Largest profit trade", "Largest loss trade",
    "Average profit trade", "Average loss trade",
    "Maximum consecutive wins ($)", "Maximum consecutive losses ($)"
]

def extract_stats(path):
    with open(path, "r", encoding="utf-16", errors="ignore") as f:
        html = f.read()
    cells = [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", c)).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", html, re.S)]
    stats = {"file": os.path.basename(path)}
    for idx in range(len(cells) - 1):
        k = cells[idx].rstrip(":")
        if k in keys:
            stats[k] = cells[idx + 1]
    return stats

for f in files:
    s = extract_stats(f)
    print("===", s.get("file"), "===")
    for k in [
        "Bars", "Total Trades", "Profit Trades (% of total)", "Loss Trades (% of total)",
        "Short Trades (won %)", "Long Trades (won %)",
        "Total Net Profit", "Gross Profit", "Gross Loss", "Profit Factor",
        "Expected Payoff", "Balance Drawdown Maximal", "Equity Drawdown Maximal",
        "Average profit trade", "Average loss trade",
        "Maximum consecutive wins ($)", "Maximum consecutive losses ($)"
    ]:
        print(f"  {k}: {s.get(k, 'N/A')}")
