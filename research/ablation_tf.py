import json
from paths import resolve_data_file, resolve_mt5_port_dir, resolve_wine_prefix, get_mt5_login, get_mt5_server

bars_m1 = []
with open(resolve_data_file("xauusd_m1_5years.jsonl"), 'r') as f:
    for line in f:
        line = line.strip()
        if line.startswith('{'):
            bars_m1.append(json.loads(line))

# Resample all M1 bars into M15 and M30
def resample(bars, mins):
    out = []
    cur = None
    cur_bucket = None
    for b in bars:
        # Format: "2020.01.02 06:00"
        d, t = b['Date'].split(' ')
        hh, mm = map(int, t.split(':'))
        bucket = (d, (hh * 60 + mm) // mins)
        if bucket != cur_bucket:
            if cur is not None:
                out.append(cur)
            cur_bucket = bucket
            cur = {'Open': b['Open'], 'High': b['High'], 'Low': b['Low'], 'Close': b['Close']}
        else:
            if b['High'] > cur['High']: cur['High'] = b['High']
            if b['Low'] < cur['Low']: cur['Low'] = b['Low']
            cur['Close'] = b['Close']
    if cur is not None:
        out.append(cur)
    return out

def sim(bars, k, min_span, max_span, buf, stop_first=False, check_inside=False, use_fresh_box=False):
    rr = 1.5
    max_exp = 15
    sh_p = sl_p = None
    p_buy_active = p_sell_active = False
    p_buy_trigger = p_buy_sl = p_buy_tp = p_buy_bar = None
    p_sell_trigger = p_sell_sl = p_sell_tp = p_sell_bar = None
    in_trade = False
    trade_side = 0
    trade_sl = trade_tp = None
    last_setup_box_b = None
    last_traded_sh = last_traded_sl = None
    win = loss = 0

    win_len = k * 2 + 1
    highs = [b['High'] for b in bars]
    lows = [b['Low'] for b in bars]
    closes = [b['Close'] for b in bars]

    for i in range(win_len, len(bars)):
        h, l, c = highs[i], lows[i], closes[i]
        w_h = highs[i - win_len + 1 : i + 1]
        w_l = lows[i - win_len + 1 : i + 1]
        max_h, min_l = max(w_h), min(w_l)
        hi_off = next(off - (win_len - 1) for off in range(win_len - 1, -1, -1) if w_h[off] == max_h)
        lo_off = next(off - (win_len - 1) for off in range(win_len - 1, -1, -1) if w_l[off] == min_l)

        is_sh = (hi_off == -k)
        is_sl = (lo_off == -k)
        new_swing = False
        if is_sh: sh_p = highs[i - k]; new_swing = True
        if is_sl: sl_p = lows[i - k]; new_swing = True

        has_box = (sh_p is not None and sl_p is not None and sh_p > sl_p)
        span = (sh_p - sl_p) if has_box else 0.0
        is_valid = has_box and (min_span <= span <= max_span)
        rel_pos = ((c - sl_p) / span) if (has_box and span > 0) else 0.5
        inside = has_box and (sl_p <= c <= sh_p)

        if in_trade:
            if trade_side == 1:
                if (l <= trade_sl) if stop_first else False: in_trade = False; loss += 1
                elif h >= trade_tp: in_trade = False; win += 1
                elif (not stop_first) and l <= trade_sl: in_trade = False; loss += 1
            else:
                if (h >= trade_sl) if stop_first else False: in_trade = False; loss += 1
                elif l <= trade_tp: in_trade = False; win += 1
                elif (not stop_first) and h >= trade_sl: in_trade = False; loss += 1

        if p_buy_active or p_sell_active:
            if new_swing or (p_buy_active and i - p_buy_bar > max_exp) or (p_sell_active and i - p_sell_bar > max_exp):
                p_buy_active = p_sell_active = False

        if not in_trade:
            if p_buy_active and h >= p_buy_trigger:
                in_trade = True; trade_side = 1; trade_sl = p_buy_sl; trade_tp = p_buy_tp; p_buy_active = p_sell_active = False
            elif p_sell_active and l <= p_sell_trigger:
                in_trade = True; trade_side = -1; trade_sl = p_sell_sl; trade_tp = p_sell_tp; p_buy_active = p_sell_active = False

        inside_ok = inside if check_inside else True
        if use_fresh_box:
            fresh = has_box and (last_traded_sh is None or sh_p != last_traded_sh or sl_p != last_traded_sl)
            can = (not in_trade) and (not p_buy_active) and (not p_sell_active) and is_valid and inside_ok and fresh
        else:
            can = (not in_trade) and (not p_buy_active) and (not p_sell_active) and is_valid and inside_ok and (is_sh or is_sl) and (last_setup_box_b is None or i - last_setup_box_b > k)

        if can:
            last_setup_box_b = i; last_traded_sh = sh_p; last_traded_sl = sl_p
            rb, rs = sh_p - (sl_p - buf), (sh_p + buf) - sl_p
            if rel_pos > 0.65:
                p_buy_active = True; p_buy_trigger = sh_p; p_buy_sl = sl_p - buf; p_buy_tp = sh_p + rb * rr; p_buy_bar = i
            elif rel_pos < 0.35:
                p_sell_active = True; p_sell_trigger = sl_p; p_sell_sl = sh_p + buf; p_sell_tp = sl_p - rs * rr; p_sell_bar = i
            else:
                p_buy_active = True; p_buy_trigger = sh_p; p_buy_sl = sl_p - buf; p_buy_tp = sh_p + rb * rr; p_buy_bar = i
                p_sell_active = True; p_sell_trigger = sl_p; p_sell_sl = sh_p + buf; p_sell_tp = sl_p - rs * rr; p_sell_bar = i

    tot = win + loss
    return tot, win, loss, round(win / tot * 100, 2) if tot else 0, round(win * rr - loss, 1)

m15 = resample(bars_m1, 15)
m30 = resample(bars_m1, 30)
print(f"Total M15 bars: {len(m15)}, M30 bars: {len(m30)}")
print("M15 OLD v6.0:", sim(m15, 3, 4.0, 32.0, 0.5, False, False, False))
print("M15 NEW v6.2:", sim(m15, 3, 4.0, 32.0, 0.5, True, True, True))
print("M30 OLD v6.0:", sim(m30, 3, 8.0, 50.0, 0.5, False, False, False))
print("M30 NEW v6.2:", sim(m30, 3, 8.0, 50.0, 0.5, True, True, True))
