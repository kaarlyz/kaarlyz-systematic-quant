import json
from paths import resolve_data_file, resolve_mt5_port_dir, resolve_wine_prefix, get_mt5_login, get_mt5_server
from collections import deque

bars = []
with open(resolve_data_file("xauusd_m1_5years.jsonl"), 'r') as f:
    for line in f:
        line = line.strip()
        if not line.startswith('{'):
            continue
        bars.append(json.loads(line))

# Take last 150,000 bars (~6 months M1)
bars = bars[-150000:]
print(f"Loaded {len(bars)} M1 bars. Price range: {bars[0]['Close']} -> {bars[-1]['Close']}")

def sim(stop_first=False, check_inside=False, use_fresh_box=False):
    k = 2
    min_span = 0.5
    max_span = 18.0
    buf = 0.2
    rr = 1.5
    max_exp = 15

    sh_p = None
    sl_p = None
    p_buy_active = False
    p_buy_trigger = None
    p_buy_sl = None
    p_buy_tp = None
    p_buy_bar = None

    p_sell_active = False
    p_sell_trigger = None
    p_sell_sl = None
    p_sell_tp = None
    p_sell_bar = None

    in_trade = False
    trade_side = 0
    trade_sl = None
    trade_tp = None

    last_setup_box_b = None
    last_traded_sh = None
    last_traded_sl = None

    win = 0
    loss = 0

    win_len = k * 2 + 1
    highs = [b['High'] for b in bars]
    lows = [b['Low'] for b in bars]
    closes = [b['Close'] for b in bars]

    for i in range(win_len, len(bars)):
        h = highs[i]
        l = lows[i]
        c = closes[i]

        # Fractal match: hi_cand == -k means highs[i-k] is strictly/highest in window [i-2k .. i]
        # Note: Pine highestbars returns offset <= 0 to the most recent occurrence of maximum
        w_h = highs[i - win_len + 1 : i + 1]
        w_l = lows[i - win_len + 1 : i + 1]
        max_h = max(w_h)
        min_l = min(w_l)
        # Pine highestbars picks most recent if tie (highest index -> smallest abs offset)
        hi_off = 0
        for off in range(win_len - 1, -1, -1):
            if w_h[off] == max_h:
                hi_off = off - (win_len - 1)
                break
        lo_off = 0
        for off in range(win_len - 1, -1, -1):
            if w_l[off] == min_l:
                lo_off = off - (win_len - 1)
                break

        is_sh = (hi_off == -k)
        is_sl = (lo_off == -k)
        new_swing = False
        if is_sh:
            sh_p = highs[i - k]
            new_swing = True
        if is_sl:
            sl_p = lows[i - k]
            new_swing = True

        has_box = (sh_p is not None and sl_p is not None and sh_p > sl_p)
        span = (sh_p - sl_p) if has_box else 0.0
        is_valid = has_box and (min_span <= span <= max_span)
        rel_pos = ((c - sl_p) / span) if (has_box and span > 0) else 0.5
        inside = has_box and (sl_p <= c <= sh_p)

        # A
        if in_trade:
            if trade_side == 1:
                if stop_first:
                    if l <= trade_sl:
                        in_trade = False; loss += 1
                    elif h >= trade_tp:
                        in_trade = False; win += 1
                else:
                    if h >= trade_tp:
                        in_trade = False; win += 1
                    elif l <= trade_sl:
                        in_trade = False; loss += 1
            else:
                if stop_first:
                    if h >= trade_sl:
                        in_trade = False; loss += 1
                    elif l <= trade_tp:
                        in_trade = False; win += 1
                else:
                    if l <= trade_tp:
                        in_trade = False; win += 1
                    elif h >= trade_sl:
                        in_trade = False; loss += 1

        # B
        if p_buy_active or p_sell_active:
            if new_swing or (p_buy_active and i - p_buy_bar > max_exp) or (p_sell_active and i - p_sell_bar > max_exp):
                p_buy_active = False
                p_sell_active = False

        # C
        if not in_trade:
            if p_buy_active and h >= p_buy_trigger:
                in_trade = True; trade_side = 1
                trade_sl = p_buy_sl; trade_tp = p_buy_tp
                p_buy_active = False; p_sell_active = False
            elif p_sell_active and l <= p_sell_trigger:
                in_trade = True; trade_side = -1
                trade_sl = p_sell_sl; trade_tp = p_sell_tp
                p_buy_active = False; p_sell_active = False

        # D
        inside_ok = inside if check_inside else True
        if use_fresh_box:
            fresh = has_box and (last_traded_sh is None or sh_p != last_traded_sh or sl_p != last_traded_sl)
            can = (not in_trade) and (not p_buy_active) and (not p_sell_active) and is_valid and inside_ok and fresh
        else:
            can = (not in_trade) and (not p_buy_active) and (not p_sell_active) and is_valid and inside_ok and (is_sh or is_sl) and (last_setup_box_b is None or i - last_setup_box_b > k)

        if can:
            last_setup_box_b = i
            last_traded_sh = sh_p
            last_traded_sl = sl_p
            rb = sh_p - (sl_p - buf)
            rs = (sh_p + buf) - sl_p
            if rel_pos > 0.65:
                p_buy_active = True; p_buy_trigger = sh_p; p_buy_sl = sl_p - buf; p_buy_tp = sh_p + rb * rr; p_buy_bar = i
            elif rel_pos < 0.35:
                p_sell_active = True; p_sell_trigger = sl_p; p_sell_sl = sh_p + buf; p_sell_tp = sl_p - rs * rr; p_sell_bar = i
            else:
                p_buy_active = True; p_buy_trigger = sh_p; p_buy_sl = sl_p - buf; p_buy_tp = sh_p + rb * rr; p_buy_bar = i
                p_sell_active = True; p_sell_trigger = sl_p; p_sell_sl = sh_p + buf; p_sell_tp = sl_p - rs * rr; p_sell_bar = i

    tot = win + loss
    wr = (win / tot * 100) if tot else 0
    net_r = win * rr - loss
    return tot, win, loss, wr, net_r

print("1. OLD v6.0 (TP-first, no inside check, cooldown):", sim(False, False, False))
print("2. Only Stop-First changed:                       ", sim(True,  False, False))
print("3. Only Inside-Box check added:                   ", sim(False, True,  False))
print("4. Only Fresh-Box (cooldown removed):             ", sim(False, False, True))
print("5. NEW v6.2 (Stop-first + Inside + Fresh):        ", sim(True,  True,  True))
print("6. Stop-First + Inside + OLD Cooldown:            ", sim(True,  True,  False))
