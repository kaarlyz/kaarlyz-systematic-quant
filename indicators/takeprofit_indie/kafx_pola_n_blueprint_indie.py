# indie:lang_version = 5
import math
from datetime import time
from indie import (
    indicator,
    param,
    plot,
    color,
    line_style,
    Optional,
    Var,
    MutSeries,
    MutSeriesF,
)
from indie.algorithms import Atr, Tr, Highest, Lowest, SinceHighest, SinceLowest
from indie.drawings import (
    Rectangle,
    LineSegment,
    LabelAbs,
    AbsolutePosition,
    Table,
    TableRow,
    TableCell,
    callout_position,
    RelativePosition,
    vertical_anchor,
    horizontal_anchor,
)
from indie.schedule import Schedule, ScheduleRule, WORKDAYS


def fmt_price(val: float, prec: int) -> str:
    if math.isnan(val):
        return '-'
    if prec <= 0:
        return f'{val:.0f}'
    if prec == 1:
        return f'{val:.1f}'
    if prec == 2:
        return f'{val:.2f}'
    if prec == 3:
        return f'{val:.3f}'
    if prec == 4:
        return f'{val:.4f}'
    return f'{val:.5f}'


def fmt_span(val: float, prec: int) -> str:
    if math.isnan(val):
        return '-'
    if val < 0.01:
        return f'{val:.5f}'
    if val < 1.0:
        return f'{val:.3f}'
    p = prec if prec < 2 else 2
    return fmt_price(val, p)


@indicator('KAFX Pola N Baku - Blueprint Engine [v6.2 Live Cockpit]', overlay_main_pane=True)
@param.bool('auto_detect', default=True, title='1. Auto-Detect Pair & Timeframe')
@param.int('override_k', default=0, min=0, max=5, title='1. Lookback k (0 = Auto, 1 = Cepat)')
@param.bool('mode_single', default=True, title='1. Disiplin Single Trade (SOP Baku)')
@param.bool('use_early_box', default=True, title='1. Tampilkan Calon Kotak Live (Preview)')
@param.int('m_swing_k', default=3, min=1, max=5, title='2. Manual Lookback Fraktal (k)')
@param.float('target_rr', default=1.5, min=1.0, max=10.0, step=0.1, title='2. Target Risk:Reward (RR)')
@param.float('m_buf_val', default=0.50, min=0.0, max=1000.0, step=0.1, title='2. Manual Buffer SL ($ / Poin / Pips)')
@param.float('m_min_span', default=8.0, min=0.0001, max=100000.0, step=0.5, title='2. Manual Min Span Kotak')
@param.float('m_max_span', default=25.0, min=0.0001, max=100000.0, step=0.5, title='2. Manual Max Span Kotak')
@param.int('max_exp_bar', default=15, min=5, max=30, title='2. Expired Rule: Batas Candle Menunggu')
@param.bool('use_session', default=True, title='3. Blokir Jam Rollover Subuh')
@param.int('roll_start_h', default=4, min=0, max=23, title='3. Jam Mulai Rollover')
@param.int('roll_end_h', default=6, min=0, max=23, title='3. Jam Selesai Rollover')
@param.str(
    'sess_tz',
    default='Asia/Jakarta',
    options=['Asia/Jakarta', 'UTC', 'America/New_York', 'Europe/London'],
    title='3. Zona Waktu Rollover',
)
@param.bool('only_ny_open', default=False, title='3. Filter Khusus NY Open (18:00-22:00 WIB)')
@param.bool('show_zones', default=True, title='4. Tampilkan Garis Zona 35% / 65%')
@param.bool('show_box', default=True, title='4. Tampilkan Kotak Konsolidasi Pola N')
@param.bool('show_pending_lines', default=True, title='4. Tampilkan Garis Entry / SL / TP (READY)')
@param.bool('show_proj', default=True, title='4. Tampilkan Proyeksi Target R:R (TP/SL Box)')
@param.bool('show_hud', default=True, title='4. Tampilkan Live HUD Dashboard')
@plot.background(color=color.RED(0.10), title='Highlight Jam Rollover')
def Main(
    self,
    auto_detect,
    override_k,
    mode_single,
    use_early_box,
    m_swing_k,
    target_rr,
    m_buf_val,
    m_min_span,
    m_max_span,
    max_exp_bar,
    use_session,
    roll_start_h,
    roll_end_h,
    sess_tz,
    only_ny_open,
    show_zones,
    show_box,
    show_pending_lines,
    show_proj,
    show_hud,
):
    # ==========================================================================
    # 1. DETEKSI ASET & TIMEFRAME (BLUEPRINT MATRIX)
    # ==========================================================================
    sym_u = self.info.ticker.upper()
    prec = self.info.price_precision

    is_gold = ('XAU' in sym_u) or ('GOLD' in sym_u)
    is_nasdaq = (
        ('NAS' in sym_u)
        or ('US100' in sym_u)
        or ('NDX' in sym_u)
        or ('USTEC' in sym_u)
        or ('QQQ' in sym_u)
    )
    is_eurusd = 'EURUSD' in sym_u
    is_gbpusd = 'GBPUSD' in sym_u
    is_gbpjpy = 'GBPJPY' in sym_u
    is_crypto = (
        ('BTC' in sym_u)
        or ('ETH' in sym_u)
        or ('SOL' in sym_u)
        or ('DOGE' in sym_u)
        or ('XRP' in sym_u)
        or ('BNB' in sym_u)
    )

    tf_mins = self.time_frame.to_minutes()
    if tf_mins < 1:
        tf_mins = 1
    tf_secs = float(self.time_frame.to_seconds())
    if tf_secs < 1.0:
        tf_secs = 60.0

    is_m1 = tf_mins == 1
    is_m5 = tf_mins == 5
    is_m15 = tf_mins == 15
    is_m30 = tf_mins == 30
    is_h1 = tf_mins == 60

    atr14_series = Atr.new(14)
    tr_series = Tr.new(True)
    atr14 = atr14_series[0]
    tr_val = tr_series[0]

    auto_min_span = 8.0
    auto_max_span = 25.0
    auto_buf = 0.50
    auto_k = 3
    asset_name = self.info.ticker
    tf_desc = 'Intraday'

    if is_gold:
        asset_name = 'XAUUSD (Emas)'
        if is_m1:
            auto_min_span = 0.50
            auto_max_span = 18.0
            auto_buf = 0.20
            auto_k = 2
            tf_desc = 'M1 (Scalp EA)'
        elif is_m5:
            auto_min_span = 2.0
            auto_max_span = 25.0
            auto_buf = 0.35
            auto_k = 2
            tf_desc = 'M5 (Scalp Moderat)'
        elif is_m15:
            auto_min_span = 4.0
            auto_max_span = 32.0
            auto_buf = 0.50
            auto_k = 3
            tf_desc = 'M15 (Prop Firm)'
        elif is_m30:
            auto_min_span = 8.0
            auto_max_span = 50.0
            auto_buf = 0.50
            auto_k = 3
            tf_desc = 'M30 (Sweet Spot)'
        elif is_h1:
            auto_min_span = 15.0
            auto_max_span = 80.0
            auto_buf = 1.00
            auto_k = 3
            tf_desc = 'H1 (Swing)'
        else:
            auto_min_span = 25.0
            auto_max_span = 80.0
            auto_buf = 2.00
            auto_k = 2
            tf_desc = 'H4+ (Kokoh)'
    elif is_nasdaq:
        asset_name = 'NAS100 (Nasdaq)'
        if is_m1:
            auto_min_span = 8.0
            auto_max_span = 75.0
            auto_buf = 1.00
            auto_k = 2
            tf_desc = 'M1 (Scalp EA)'
        elif is_m5:
            auto_min_span = 15.0
            auto_max_span = 90.0
            auto_buf = 1.50
            auto_k = 2
            tf_desc = 'M5 (Scalp Moderat)'
        elif is_m15:
            auto_min_span = 25.0
            auto_max_span = 120.0
            auto_buf = 2.00
            auto_k = 3
            tf_desc = 'M15 (Prop Firm)'
        elif is_m30:
            auto_min_span = 40.0
            auto_max_span = 180.0
            auto_buf = 2.50
            auto_k = 3
            tf_desc = 'M30 (Sweet Spot)'
        else:
            auto_min_span = 60.0
            auto_max_span = 350.0
            auto_buf = 4.00
            auto_k = 3
            tf_desc = 'H1/H4 (Swing)'
    elif is_eurusd:
        asset_name = 'EURUSD (Forex)'
        if is_m1:
            auto_min_span = 0.0003
            auto_max_span = 0.0015
            auto_buf = 0.0001
            auto_k = 2
            tf_desc = 'M1 (Scalp)'
        elif is_m15:
            auto_min_span = 0.0012
            auto_max_span = 0.0035
            auto_buf = 0.0002
            auto_k = 3
            tf_desc = 'M15 (Intraday)'
        elif is_m30:
            auto_min_span = 0.0018
            auto_max_span = 0.0050
            auto_buf = 0.00025
            auto_k = 3
            tf_desc = 'M30 (Sweet Spot)'
        else:
            auto_min_span = 0.0030
            auto_max_span = 0.0090
            auto_buf = 0.0003
            auto_k = 3
            tf_desc = 'H1 (Swing)'
    elif is_gbpusd:
        asset_name = 'GBPUSD (Cable)'
        if is_m30:
            auto_min_span = 0.0022
            auto_max_span = 0.0065
            auto_buf = 0.0003
            auto_k = 3
            tf_desc = 'M30 (Sweet Spot)'
        elif is_m15:
            auto_min_span = 0.0015
            auto_max_span = 0.0045
            auto_buf = 0.0002
            auto_k = 3
            tf_desc = 'M15 (Intraday)'
        else:
            auto_min_span = 0.0005
            auto_max_span = 0.0020
            auto_buf = 0.0001
            auto_k = 2
            tf_desc = 'M1/M5 (Scalp)'
    elif is_gbpjpy:
        asset_name = 'GBPJPY (Guppy)'
        if is_m30:
            auto_min_span = 0.28
            auto_max_span = 0.90
            auto_buf = 0.03
            auto_k = 3
            tf_desc = 'M30 (Sweet Spot)'
        else:
            auto_min_span = 0.15
            auto_max_span = 0.50
            auto_buf = 0.02
            auto_k = 2
            tf_desc = 'M15/M1 (Intraday)'
    elif is_crypto:
        asset_name = 'Kripto (' + self.info.ticker + ')'
        safe_atr = atr14 if not math.isnan(atr14) else 0.0
        auto_min_span = safe_atr * 0.8
        auto_max_span = safe_atr * 3.5
        auto_buf = safe_atr * 0.1
        auto_k = 3
        tf_desc = 'Kripto Auto-ATR'
    else:
        asset_name = self.info.ticker
        safe_atr = atr14 if not math.isnan(atr14) else 0.0
        auto_min_span = safe_atr * 0.8
        auto_max_span = safe_atr * 3.5
        auto_buf = safe_atr * 0.1
        auto_k = 3
        tf_desc = 'Adaptive ATR'

    final_min_span = auto_min_span if auto_detect else m_min_span
    final_max_span = auto_max_span if auto_detect else m_max_span
    final_buf = auto_buf if auto_detect else m_buf_val
    final_k = override_k if override_k > 0 else (auto_k if auto_detect else m_swing_k)
    win_len = final_k * 2 + 1

    # Pastikan buffer historis cukup untuk index [final_k]
    self.high.request_size(win_len)
    self.low.request_size(win_len)
    self.time.request_size(win_len)

    # ==========================================================================
    # 2. FILTER JAM ROLLOVER & NY OPEN SCHEDULE
    # ==========================================================================
    roll_sched_var = Var[Optional[Schedule]].new(None)
    ny_sched_var = Var[Optional[Schedule]].new(None)

    if roll_sched_var.get() is None and roll_start_h != roll_end_h:
        roll_sched_var.set(
            Schedule(
                rules=[
                    ScheduleRule(
                        start=time(hour=roll_start_h, minute=0),
                        end=time(hour=roll_end_h, minute=0),
                        days=WORKDAYS,
                    )
                ],
                timezone=sess_tz,
            )
        )

    if ny_sched_var.get() is None:
        ny_sched_var.set(
            Schedule(
                rules=[
                    ScheduleRule(
                        start=time(hour=11, minute=0),
                        end=time(hour=15, minute=0),
                        days=WORKDAYS,
                    )
                ],
                timezone='UTC',
            )
        )

    is_rollover = False
    if use_session and (roll_start_h != roll_end_h) and (not math.isnan(self.time[0])):
        opt_rs = roll_sched_var.get()
        if opt_rs is not None:
            is_rollover = self.time[0] in opt_rs.value()

    is_ny_allowed = True
    if only_ny_open and (not math.isnan(self.time[0])):
        opt_ns = ny_sched_var.get()
        if opt_ns is not None:
            is_ny_allowed = self.time[0] in opt_ns.value()

    # ==========================================================================
    # 3. STATE PERSISTENT (ROLLBACKABLE MUTSERIES & VARS)
    # ==========================================================================
    sh_p = MutSeriesF.new(init=math.nan)
    sh_t = MutSeriesF.new(init=math.nan)
    sl_p = MutSeriesF.new(init=math.nan)
    sl_t = MutSeriesF.new(init=math.nan)

    p_buy_active = MutSeries[bool].new(init=False)
    p_buy_trigger = MutSeriesF.new(init=math.nan)
    p_buy_sl = MutSeriesF.new(init=math.nan)
    p_buy_tp = MutSeriesF.new(init=math.nan)
    p_buy_t = MutSeriesF.new(init=math.nan)
    p_buy_bar = MutSeries[int].new(init=-1)

    p_sell_active = MutSeries[bool].new(init=False)
    p_sell_trigger = MutSeriesF.new(init=math.nan)
    p_sell_sl = MutSeriesF.new(init=math.nan)
    p_sell_tp = MutSeriesF.new(init=math.nan)
    p_sell_t = MutSeriesF.new(init=math.nan)
    p_sell_bar = MutSeries[int].new(init=-1)

    in_trade = MutSeries[bool].new(init=False)
    trade_side = MutSeries[int].new(init=0)
    trade_entry = MutSeriesF.new(init=math.nan)
    trade_sl = MutSeriesF.new(init=math.nan)
    trade_tp = MutSeriesF.new(init=math.nan)

    win_count = MutSeries[int].new(init=0)
    loss_count = MutSeries[int].new(init=0)
    last_traded_sh = MutSeriesF.new(init=math.nan)
    last_traded_sl = MutSeriesF.new(init=math.nan)

    if self.bar_index > 0:
        sh_p[0] = sh_p[1]
        sh_t[0] = sh_t[1]
        sl_p[0] = sl_p[1]
        sl_t[0] = sl_t[1]

        p_buy_active[0] = p_buy_active[1]
        p_buy_trigger[0] = p_buy_trigger[1]
        p_buy_sl[0] = p_buy_sl[1]
        p_buy_tp[0] = p_buy_tp[1]
        p_buy_t[0] = p_buy_t[1]
        p_buy_bar[0] = p_buy_bar[1]

        p_sell_active[0] = p_sell_active[1]
        p_sell_trigger[0] = p_sell_trigger[1]
        p_sell_sl[0] = p_sell_sl[1]
        p_sell_tp[0] = p_sell_tp[1]
        p_sell_t[0] = p_sell_t[1]
        p_sell_bar[0] = p_sell_bar[1]

        in_trade[0] = in_trade[1]
        trade_side[0] = trade_side[1]
        trade_entry[0] = trade_entry[1]
        trade_sl[0] = trade_sl[1]
        trade_tp[0] = trade_tp[1]

        win_count[0] = win_count[1]
        loss_count[0] = loss_count[1]
        last_traded_sh[0] = last_traded_sh[1]
        last_traded_sl[0] = last_traded_sl[1]

    live_tp_var = Var[Optional[Rectangle]].new(None)
    live_sl_var = Var[Optional[Rectangle]].new(None)

    active_box_var = Var[Optional[Rectangle]].new(None)
    dev_box_var = Var[Optional[Rectangle]].new(None)
    line_65_var = Var[Optional[LineSegment]].new(None)
    line_35_var = Var[Optional[LineSegment]].new(None)

    ln_buy_var = Var[Optional[LineSegment]].new(None)
    ln_sell_var = Var[Optional[LineSegment]].new(None)
    ln_sl_var = Var[Optional[LineSegment]].new(None)
    ln_tp_var = Var[Optional[LineSegment]].new(None)
    lb_buy_var = Var[Optional[LabelAbs]].new(None)
    lb_sell_var = Var[Optional[LabelAbs]].new(None)
    lb_sl_var = Var[Optional[LabelAbs]].new(None)
    lb_tp_var = Var[Optional[LabelAbs]].new(None)
    dash_var = Var[Optional[Table]].new(None)

    # Warna tema Blueprint v6.2
    c_green = color.hex('#10b981')
    c_red = color.hex('#ef4444')
    c_blue = color.hex('#3b82f6')
    c_amber = color.hex('#f59e0b')
    c_cyan = color.hex('#38bdf8')
    c_slate = color.hex('#64748b')
    c_muted = color.hex('#94a3b8')
    c_hdr = color.hex('#1e40af')

    # ==========================================================================
    # 4. DETEKSI FRAKTAL ANTI-REPAINT & CALON KOTAK LIVE
    # ==========================================================================
    hi_cand_s = SinceHighest.new(self.high, win_len)
    lo_cand_s = SinceLowest.new(self.low, win_len)
    dev_hi_s = Highest.new(self.high, win_len)
    dev_lo_s = Lowest.new(self.low, win_len)

    hi_off = hi_cand_s[0]
    lo_off = lo_cand_s[0]
    dev_hi = dev_hi_s[0]
    dev_lo = dev_lo_s[0]
    dev_span = (dev_hi - dev_lo) if (not math.isnan(dev_hi) and not math.isnan(dev_lo)) else 0.0
    dev_valid = (dev_span >= final_min_span) and (dev_span <= final_max_span)

    enough_bars = self.bar_index >= (win_len - 1)
    is_sh = self.is_closed_bar and enough_bars and (hi_off == final_k)
    is_sl = self.is_closed_bar and enough_bars and (lo_off == final_k)

    new_swing_formed = False
    if is_sh:
        sh_p[0] = self.high[final_k]
        sh_t[0] = self.time[final_k]
        new_swing_formed = True

    if is_sl:
        sl_p[0] = self.low[final_k]
        sl_t[0] = self.time[final_k]
        new_swing_formed = True

    cur_sh_p = sh_p[0]
    cur_sh_t = sh_t[0]
    cur_sl_p = sl_p[0]
    cur_sl_t = sl_t[0]

    has_box = (not math.isnan(cur_sh_p)) and (not math.isnan(cur_sl_p)) and (cur_sh_p > cur_sl_p)
    span = (cur_sh_p - cur_sl_p) if has_box else 0.0
    is_valid_span = has_box and (final_max_span > 0.0) and (span >= final_min_span) and (span <= final_max_span)

    rel_pos = ((self.close[0] - cur_sl_p) / span) if (has_box and span > 0.0) else 0.5
    is_inside_box = has_box and (self.close[0] >= cur_sl_p) and (self.close[0] <= cur_sh_p)
    level_65 = (cur_sl_p + span * 0.65) if has_box else math.nan
    level_35 = (cur_sl_p + span * 0.35) if has_box else math.nan

    # ==========================================================================
    # 5. KOTAK KONSOLIDASI RESMI & CALON KOTAK LIVE (PADA BAR TERAKHIR)
    # ==========================================================================
    if self.is_last_bar:
        # Calon Kotak Live
        if dev_box_var.get() is None:
            dev_box_var.set(
                Rectangle(
                    AbsolutePosition(self.time[0], self.high[0]),
                    AbsolutePosition(self.time[0], self.low[0]),
                    line_style=line_style.DOTTED,
                    line_width=1,
                    line_color=color.rgba(100, 116, 139, 0.35),
                    bg_color=color.rgba(100, 116, 139, 0.04),
                )
            )
        opt_dev = dev_box_var.get()
        if opt_dev is not None:
            dev_obj = opt_dev.value()
            show_dev = (
                show_box
                and use_early_box
                and enough_bars
                and (not has_box or dev_hi != cur_sh_p or dev_lo != cur_sl_p)
            )
            if show_dev:
                left_dev_t = self.time[win_len - 1]
                right_dev_t = self.time[0] + tf_secs * 4.0
                dev_obj.point_a = AbsolutePosition(left_dev_t, dev_hi)
                dev_obj.point_b = AbsolutePosition(right_dev_t, dev_lo)
                if dev_valid:
                    dev_obj.line_color = color.rgba(245, 158, 11, 0.45)
                    dev_obj.bg_color = color.rgba(245, 158, 11, 0.04)
                else:
                    dev_obj.line_color = color.rgba(100, 116, 139, 0.35)
                    dev_obj.bg_color = color.rgba(100, 116, 139, 0.03)
                self.chart.draw(dev_obj)
            else:
                self.chart.erase(dev_obj)

        # Kotak Fraktal Resmi + Garis Zona 35% / 65%
        if active_box_var.get() is None:
            active_box_var.set(
                Rectangle(
                    AbsolutePosition(self.time[0], self.high[0]),
                    AbsolutePosition(self.time[0], self.low[0]),
                    line_style=line_style.DASHED,
                    line_width=1,
                    line_color=color.rgba(59, 130, 246, 0.65),
                    bg_color=color.rgba(59, 130, 246, 0.06),
                )
            )
        if line_65_var.get() is None:
            line_65_var.set(
                LineSegment(
                    AbsolutePosition(self.time[0], self.close[0]),
                    AbsolutePosition(self.time[0], self.close[0]),
                    color=color.rgba(16, 185, 129, 0.5),
                    line_style=line_style.DOTTED,
                    line_width=1,
                )
            )
        if line_35_var.get() is None:
            line_35_var.set(
                LineSegment(
                    AbsolutePosition(self.time[0], self.close[0]),
                    AbsolutePosition(self.time[0], self.close[0]),
                    color=color.rgba(239, 68, 68, 0.5),
                    line_style=line_style.DOTTED,
                    line_width=1,
                )
            )

        opt_act = active_box_var.get()
        opt_l65 = line_65_var.get()
        opt_l35 = line_35_var.get()
        if (opt_act is not None) and (opt_l65 is not None) and (opt_l35 is not None):
            act_obj = opt_act.value()
            l65_obj = opt_l65.value()
            l35_obj = opt_l35.value()

            if show_box and has_box:
                left_t = cur_sh_t if cur_sh_t < cur_sl_t else cur_sl_t
                right_t = self.time[0] + tf_secs * 8.0
                act_obj.point_a = AbsolutePosition(left_t, cur_sh_p)
                act_obj.point_b = AbsolutePosition(right_t, cur_sl_p)
                if is_valid_span:
                    act_obj.line_color = color.rgba(59, 130, 246, 0.65)
                    act_obj.bg_color = color.rgba(59, 130, 246, 0.06)
                else:
                    act_obj.line_color = color.rgba(100, 116, 139, 0.60)
                    act_obj.bg_color = color.rgba(100, 116, 139, 0.05)
                self.chart.draw(act_obj)

                if show_zones and is_valid_span:
                    l65_obj.point_a = AbsolutePosition(left_t, level_65)
                    l65_obj.point_b = AbsolutePosition(right_t, level_65)
                    l35_obj.point_a = AbsolutePosition(left_t, level_35)
                    l35_obj.point_b = AbsolutePosition(right_t, level_35)
                    self.chart.draw(l65_obj)
                    self.chart.draw(l35_obj)
                else:
                    self.chart.erase(l65_obj)
                    self.chart.erase(l35_obj)
            else:
                self.chart.erase(act_obj)
                self.chart.erase(l65_obj)
                self.chart.erase(l35_obj)

    # ==========================================================================
    # 6. BLUEPRINT ENGINE: EVALUASI TRADE, EXPIRED RULE, TRIGGER & PENDING ORDER
    # ==========================================================================
    # A. Evaluasi Trade Aktif (Pessimistic Stop-First Intrabar)
    if in_trade[0]:
        if trade_side[0] == 1:
            if self.low[0] <= trade_sl[0]:
                in_trade[0] = False
                loss_count[0] = loss_count[0] + 1

                opt_sl_b = live_sl_var.get()
                if opt_sl_b is not None:
                    b = opt_sl_b.value()
                    b.point_b = AbsolutePosition(self.time[0], trade_sl[0])
                    b.bg_color = color.rgba(239, 68, 68, 0.35)
                    self.chart.draw(b)
                opt_tp_b = live_tp_var.get()
                if opt_tp_b is not None:
                    b2 = opt_tp_b.value()
                    b2.point_b = AbsolutePosition(self.time[0], trade_entry[0])
                    self.chart.draw(b2)
                live_tp_var.set(None)
                live_sl_var.set(None)

                self.chart.draw(
                    LabelAbs(
                        'SL HIT (-1.0R)',
                        AbsolutePosition(self.time[0], trade_sl[0]),
                        font_size=10,
                        text_color=color.WHITE,
                        bg_color=c_red,
                        callout_position=callout_position.TOP_RIGHT,
                    )
                )
            elif self.high[0] >= trade_tp[0]:
                in_trade[0] = False
                win_count[0] = win_count[0] + 1

                opt_tp_b = live_tp_var.get()
                if opt_tp_b is not None:
                    b = opt_tp_b.value()
                    b.point_b = AbsolutePosition(self.time[0], trade_entry[0])
                    b.bg_color = color.rgba(16, 185, 129, 0.35)
                    self.chart.draw(b)
                opt_sl_b = live_sl_var.get()
                if opt_sl_b is not None:
                    b2 = opt_sl_b.value()
                    b2.point_b = AbsolutePosition(self.time[0], trade_sl[0])
                    self.chart.draw(b2)
                live_tp_var.set(None)
                live_sl_var.set(None)

                self.chart.draw(
                    LabelAbs(
                        f'TP HIT (+{target_rr:.1f}R)',
                        AbsolutePosition(self.time[0], trade_tp[0]),
                        font_size=10,
                        text_color=color.WHITE,
                        bg_color=c_green,
                        callout_position=callout_position.BOTTOM_RIGHT,
                    )
                )
            else:
                right_proj = self.time[0] + tf_secs * 2.0
                opt_tp_b = live_tp_var.get()
                if opt_tp_b is not None:
                    b = opt_tp_b.value()
                    b.point_b = AbsolutePosition(right_proj, trade_entry[0])
                    self.chart.draw(b)
                opt_sl_b = live_sl_var.get()
                if opt_sl_b is not None:
                    b2 = opt_sl_b.value()
                    b2.point_b = AbsolutePosition(right_proj, trade_sl[0])
                    self.chart.draw(b2)

        elif trade_side[0] == -1:
            if self.high[0] >= trade_sl[0]:
                in_trade[0] = False
                loss_count[0] = loss_count[0] + 1

                opt_sl_b = live_sl_var.get()
                if opt_sl_b is not None:
                    b = opt_sl_b.value()
                    b.point_b = AbsolutePosition(self.time[0], trade_entry[0])
                    b.bg_color = color.rgba(239, 68, 68, 0.35)
                    self.chart.draw(b)
                opt_tp_b = live_tp_var.get()
                if opt_tp_b is not None:
                    b2 = opt_tp_b.value()
                    b2.point_b = AbsolutePosition(self.time[0], trade_tp[0])
                    self.chart.draw(b2)
                live_tp_var.set(None)
                live_sl_var.set(None)

                self.chart.draw(
                    LabelAbs(
                        'SL HIT (-1.0R)',
                        AbsolutePosition(self.time[0], trade_sl[0]),
                        font_size=10,
                        text_color=color.WHITE,
                        bg_color=c_red,
                        callout_position=callout_position.BOTTOM_RIGHT,
                    )
                )
            elif self.low[0] <= trade_tp[0]:
                in_trade[0] = False
                win_count[0] = win_count[0] + 1

                opt_tp_b = live_tp_var.get()
                if opt_tp_b is not None:
                    b = opt_tp_b.value()
                    b.point_b = AbsolutePosition(self.time[0], trade_tp[0])
                    b.bg_color = color.rgba(16, 185, 129, 0.35)
                    self.chart.draw(b)
                opt_sl_b = live_sl_var.get()
                if opt_sl_b is not None:
                    b2 = opt_sl_b.value()
                    b2.point_b = AbsolutePosition(self.time[0], trade_entry[0])
                    self.chart.draw(b2)
                live_tp_var.set(None)
                live_sl_var.set(None)

                self.chart.draw(
                    LabelAbs(
                        f'TP HIT (+{target_rr:.1f}R)',
                        AbsolutePosition(self.time[0], trade_tp[0]),
                        font_size=10,
                        text_color=color.WHITE,
                        bg_color=c_green,
                        callout_position=callout_position.TOP_RIGHT,
                    )
                )
            else:
                right_proj = self.time[0] + tf_secs * 2.0
                opt_tp_b = live_tp_var.get()
                if opt_tp_b is not None:
                    b = opt_tp_b.value()
                    b.point_b = AbsolutePosition(right_proj, trade_tp[0])
                    self.chart.draw(b)
                opt_sl_b = live_sl_var.get()
                if opt_sl_b is not None:
                    b2 = opt_sl_b.value()
                    b2.point_b = AbsolutePosition(right_proj, trade_entry[0])
                    self.chart.draw(b2)

    # B. Cek Expired Rule Pada Pending Order (Saat Candle Close)
    if self.is_closed_bar and (p_buy_active[0] or p_sell_active[0]):
        buy_exp = p_buy_active[0] and ((self.bar_index - p_buy_bar[0]) > max_exp_bar)
        sell_exp = p_sell_active[0] and ((self.bar_index - p_sell_bar[0]) > max_exp_bar)
        if new_swing_formed or buy_exp or sell_exp:
            p_buy_active[0] = False
            p_sell_active[0] = False
            self.chart.draw(
                LabelAbs(
                    f'EXPIRED (>{max_exp_bar} Bar)',
                    AbsolutePosition(self.time[0], self.high[0]),
                    font_size=10,
                    text_color=color.WHITE,
                    bg_color=c_slate,
                    callout_position=callout_position.BOTTOM_RIGHT,
                )
            )

    # C. Cek Trigger Pending Order (Realtime Breakout)
    can_enter = True if (not mode_single) else (not in_trade[0])
    safe_tr = tr_val if not math.isnan(tr_val) else 0.0
    atr_off = safe_tr * 0.4

    if can_enter:
        if p_buy_active[0] and (self.high[0] >= p_buy_trigger[0]):
            in_trade[0] = True
            trade_side[0] = 1
            trade_entry[0] = p_buy_trigger[0]
            trade_sl[0] = p_buy_sl[0]
            trade_tp[0] = p_buy_tp[0]
            p_buy_active[0] = False
            p_sell_active[0] = False

            self.chart.draw(
                LabelAbs(
                    'BUY FILLED @' + fmt_price(trade_entry[0], prec),
                    AbsolutePosition(self.time[0], self.low[0] - atr_off),
                    font_size=11,
                    text_color=color.WHITE,
                    bg_color=c_green,
                    callout_position=callout_position.TOP_RIGHT,
                )
            )

            if show_proj:
                right_b = self.time[0] + tf_secs * 4.0
                tp_box = Rectangle(
                    AbsolutePosition(self.time[0], trade_tp[0]),
                    AbsolutePosition(right_b, trade_entry[0]),
                    line_style=line_style.SOLID,
                    line_width=1,
                    line_color=c_green,
                    bg_color=color.rgba(16, 185, 129, 0.15),
                )
                sl_box = Rectangle(
                    AbsolutePosition(self.time[0], trade_entry[0]),
                    AbsolutePosition(right_b, trade_sl[0]),
                    line_style=line_style.SOLID,
                    line_width=1,
                    line_color=c_red,
                    bg_color=color.rgba(239, 68, 68, 0.15),
                )
                self.chart.draw(tp_box)
                self.chart.draw(sl_box)
                live_tp_var.set(tp_box)
                live_sl_var.set(sl_box)

        elif p_sell_active[0] and (self.low[0] <= p_sell_trigger[0]):
            in_trade[0] = True
            trade_side[0] = -1
            trade_entry[0] = p_sell_trigger[0]
            trade_sl[0] = p_sell_sl[0]
            trade_tp[0] = p_sell_tp[0]
            p_buy_active[0] = False
            p_sell_active[0] = False

            self.chart.draw(
                LabelAbs(
                    'SELL FILLED @' + fmt_price(trade_entry[0], prec),
                    AbsolutePosition(self.time[0], self.high[0] + atr_off),
                    font_size=11,
                    text_color=color.WHITE,
                    bg_color=c_red,
                    callout_position=callout_position.BOTTOM_RIGHT,
                )
            )

            if show_proj:
                right_b = self.time[0] + tf_secs * 4.0
                tp_box = Rectangle(
                    AbsolutePosition(self.time[0], trade_entry[0]),
                    AbsolutePosition(right_b, trade_tp[0]),
                    line_style=line_style.SOLID,
                    line_width=1,
                    line_color=c_green,
                    bg_color=color.rgba(16, 185, 129, 0.15),
                )
                sl_box = Rectangle(
                    AbsolutePosition(self.time[0], trade_sl[0]),
                    AbsolutePosition(right_b, trade_entry[0]),
                    line_style=line_style.SOLID,
                    line_width=1,
                    line_color=c_red,
                    bg_color=color.rgba(239, 68, 68, 0.15),
                )
                self.chart.draw(tp_box)
                self.chart.draw(sl_box)
                live_tp_var.set(tp_box)
                live_sl_var.set(sl_box)

    # D. Pasang Pending Order Baru (Candle Close + Harga Masih Di Dalam Kotak)
    is_fresh_box = has_box and (
        math.isnan(last_traded_sh[0])
        or (cur_sh_p != last_traded_sh[0])
        or (cur_sl_p != last_traded_sl[0])
    )
    can_enter_after = True if (not mode_single) else (not in_trade[0])
    can_place_order = (
        self.is_closed_bar
        and can_enter_after
        and (not p_buy_active[0])
        and (not p_sell_active[0])
        and is_valid_span
        and is_inside_box
        and is_fresh_box
        and (not is_rollover)
        and is_ny_allowed
    )

    if can_place_order:
        last_traded_sh[0] = cur_sh_p
        last_traded_sl[0] = cur_sl_p
        risk_buy = cur_sh_p - (cur_sl_p - final_buf)
        risk_sell = (cur_sh_p + final_buf) - cur_sl_p

        if rel_pos > 0.65:
            p_buy_active[0] = True
            p_buy_trigger[0] = cur_sh_p
            p_buy_sl[0] = cur_sl_p - final_buf
            p_buy_tp[0] = cur_sh_p + (risk_buy * target_rr)
            p_buy_t[0] = self.time[0]
            p_buy_bar[0] = self.bar_index

            self.chart.draw(
                LabelAbs(
                    'READY BUY @'
                    + fmt_price(p_buy_trigger[0], prec)
                    + '\nSL: '
                    + fmt_price(p_buy_sl[0], prec)
                    + ' | TP: '
                    + fmt_price(p_buy_tp[0], prec),
                    AbsolutePosition(self.time[0], cur_sh_p),
                    font_size=10,
                    text_color=color.WHITE,
                    bg_color=c_green,
                    callout_position=callout_position.BOTTOM_RIGHT,
                )
            )
        elif rel_pos < 0.35:
            p_sell_active[0] = True
            p_sell_trigger[0] = cur_sl_p
            p_sell_sl[0] = cur_sh_p + final_buf
            p_sell_tp[0] = cur_sl_p - (risk_sell * target_rr)
            p_sell_t[0] = self.time[0]
            p_sell_bar[0] = self.bar_index

            self.chart.draw(
                LabelAbs(
                    'READY SELL @'
                    + fmt_price(p_sell_trigger[0], prec)
                    + '\nSL: '
                    + fmt_price(p_sell_sl[0], prec)
                    + ' | TP: '
                    + fmt_price(p_sell_tp[0], prec),
                    AbsolutePosition(self.time[0], cur_sl_p),
                    font_size=10,
                    text_color=color.WHITE,
                    bg_color=c_red,
                    callout_position=callout_position.TOP_RIGHT,
                )
            )
        else:
            p_buy_active[0] = True
            p_buy_trigger[0] = cur_sh_p
            p_buy_sl[0] = cur_sl_p - final_buf
            p_buy_tp[0] = cur_sh_p + (risk_buy * target_rr)
            p_buy_t[0] = self.time[0]
            p_buy_bar[0] = self.bar_index

            p_sell_active[0] = True
            p_sell_trigger[0] = cur_sl_p
            p_sell_sl[0] = cur_sh_p + final_buf
            p_sell_tp[0] = cur_sl_p - (risk_sell * target_rr)
            p_sell_t[0] = self.time[0]
            p_sell_bar[0] = self.bar_index

            self.chart.draw(
                LabelAbs(
                    'READY STRADDLE\nBuy @'
                    + fmt_price(p_buy_trigger[0], prec)
                    + ' | Sell @'
                    + fmt_price(p_sell_trigger[0], prec),
                    AbsolutePosition(self.time[0], (cur_sh_p + cur_sl_p) / 2.0),
                    font_size=10,
                    text_color=color.WHITE,
                    bg_color=c_blue,
                    callout_position=callout_position.BOTTOM_LEFT,
                )
            )

    # ==========================================================================
    # 7. GARIS HORIZONTAL LIVE PENDING ORDER & LIVE HUD COCKPIT TABLE
    # ==========================================================================
    if self.is_last_bar:
        # Inisialisasi pool garis & label pending order sekali saja
        if ln_buy_var.get() is None:
            ln_buy_var.set(
                LineSegment(
                    AbsolutePosition(self.time[0], self.close[0]),
                    AbsolutePosition(self.time[0], self.close[0]),
                    color=c_green,
                    line_style=line_style.SOLID,
                    line_width=2,
                )
            )
        if ln_sell_var.get() is None:
            ln_sell_var.set(
                LineSegment(
                    AbsolutePosition(self.time[0], self.close[0]),
                    AbsolutePosition(self.time[0], self.close[0]),
                    color=c_red,
                    line_style=line_style.SOLID,
                    line_width=2,
                )
            )
        if ln_sl_var.get() is None:
            ln_sl_var.set(
                LineSegment(
                    AbsolutePosition(self.time[0], self.close[0]),
                    AbsolutePosition(self.time[0], self.close[0]),
                    color=color.rgba(239, 68, 68, 0.7),
                    line_style=line_style.DASHED,
                    line_width=1,
                )
            )
        if ln_tp_var.get() is None:
            ln_tp_var.set(
                LineSegment(
                    AbsolutePosition(self.time[0], self.close[0]),
                    AbsolutePosition(self.time[0], self.close[0]),
                    color=color.rgba(16, 185, 129, 0.7),
                    line_style=line_style.DASHED,
                    line_width=1,
                )
            )
        if lb_buy_var.get() is None:
            lb_buy_var.set(
                LabelAbs(
                    '',
                    AbsolutePosition(self.time[0], self.close[0]),
                    font_size=10,
                    text_color=color.WHITE,
                    bg_color=c_green,
                    callout_position=callout_position.BOTTOM_LEFT,
                )
            )
        if lb_sell_var.get() is None:
            lb_sell_var.set(
                LabelAbs(
                    '',
                    AbsolutePosition(self.time[0], self.close[0]),
                    font_size=10,
                    text_color=color.WHITE,
                    bg_color=c_red,
                    callout_position=callout_position.BOTTOM_LEFT,
                )
            )
        if lb_sl_var.get() is None:
            lb_sl_var.set(
                LabelAbs(
                    '',
                    AbsolutePosition(self.time[0], self.close[0]),
                    font_size=10,
                    text_color=color.WHITE,
                    bg_color=color.rgba(239, 68, 68, 0.8),
                    callout_position=callout_position.BOTTOM_LEFT,
                )
            )
        if lb_tp_var.get() is None:
            lb_tp_var.set(
                LabelAbs(
                    '',
                    AbsolutePosition(self.time[0], self.close[0]),
                    font_size=10,
                    text_color=color.WHITE,
                    bg_color=color.rgba(16, 185, 129, 0.8),
                    callout_position=callout_position.BOTTOM_LEFT,
                )
            )

        opt_ln_buy = ln_buy_var.get()
        opt_ln_sell = ln_sell_var.get()
        opt_ln_sl = ln_sl_var.get()
        opt_ln_tp = ln_tp_var.get()
        opt_lb_buy = lb_buy_var.get()
        opt_lb_sell = lb_sell_var.get()
        opt_lb_sl = lb_sl_var.get()
        opt_lb_tp = lb_tp_var.get()

        if (
            (opt_ln_buy is not None)
            and (opt_ln_sell is not None)
            and (opt_ln_sl is not None)
            and (opt_ln_tp is not None)
            and (opt_lb_buy is not None)
            and (opt_lb_sell is not None)
            and (opt_lb_sl is not None)
            and (opt_lb_tp is not None)
        ):
            ln_buy = opt_ln_buy.value()
            ln_sell = opt_ln_sell.value()
            ln_sl = opt_ln_sl.value()
            ln_tp = opt_ln_tp.value()
            lb_buy = opt_lb_buy.value()
            lb_sell = opt_lb_sell.value()
            lb_sl = opt_lb_sl.value()
            lb_tp = opt_lb_tp.value()

            t_end = self.time[0] + tf_secs * 14.0
            has_single_sltp = False

            if show_pending_lines and p_buy_active[0]:
                ln_buy.point_a = AbsolutePosition(p_buy_t[0], p_buy_trigger[0])
                ln_buy.point_b = AbsolutePosition(t_end, p_buy_trigger[0])
                lb_buy.text = 'BUY STOP: ' + fmt_price(p_buy_trigger[0], prec)
                lb_buy.position = AbsolutePosition(t_end, p_buy_trigger[0])
                self.chart.draw(ln_buy)
                self.chart.draw(lb_buy)

                if not p_sell_active[0]:
                    has_single_sltp = True
                    ln_sl.point_a = AbsolutePosition(p_buy_t[0], p_buy_sl[0])
                    ln_sl.point_b = AbsolutePosition(t_end, p_buy_sl[0])
                    ln_tp.point_a = AbsolutePosition(p_buy_t[0], p_buy_tp[0])
                    ln_tp.point_b = AbsolutePosition(t_end, p_buy_tp[0])
                    lb_sl.text = 'SL: ' + fmt_price(p_buy_sl[0], prec)
                    lb_sl.position = AbsolutePosition(t_end, p_buy_sl[0])
                    lb_tp.text = 'TP: ' + fmt_price(p_buy_tp[0], prec)
                    lb_tp.position = AbsolutePosition(t_end, p_buy_tp[0])
            else:
                self.chart.erase(ln_buy)
                self.chart.erase(lb_buy)

            if show_pending_lines and p_sell_active[0]:
                ln_sell.point_a = AbsolutePosition(p_sell_t[0], p_sell_trigger[0])
                ln_sell.point_b = AbsolutePosition(t_end, p_sell_trigger[0])
                lb_sell.text = 'SELL STOP: ' + fmt_price(p_sell_trigger[0], prec)
                lb_sell.position = AbsolutePosition(t_end, p_sell_trigger[0])
                self.chart.draw(ln_sell)
                self.chart.draw(lb_sell)

                if not p_buy_active[0]:
                    has_single_sltp = True
                    ln_sl.point_a = AbsolutePosition(p_sell_t[0], p_sell_sl[0])
                    ln_sl.point_b = AbsolutePosition(t_end, p_sell_sl[0])
                    ln_tp.point_a = AbsolutePosition(p_sell_t[0], p_sell_tp[0])
                    ln_tp.point_b = AbsolutePosition(t_end, p_sell_tp[0])
                    lb_sl.text = 'SL: ' + fmt_price(p_sell_sl[0], prec)
                    lb_sl.position = AbsolutePosition(t_end, p_sell_sl[0])
                    lb_tp.text = 'TP: ' + fmt_price(p_sell_tp[0], prec)
                    lb_tp.position = AbsolutePosition(t_end, p_sell_tp[0])
            else:
                self.chart.erase(ln_sell)
                self.chart.erase(lb_sell)

            if show_pending_lines and has_single_sltp:
                self.chart.draw(ln_sl)
                self.chart.draw(ln_tp)
                self.chart.draw(lb_sl)
                self.chart.draw(lb_tp)
            else:
                self.chart.erase(ln_sl)
                self.chart.erase(ln_tp)
                self.chart.erase(lb_sl)
                self.chart.erase(lb_tp)

        # HUD Cockpit Table
        if dash_var.get() is None:
            dash_var.set(
                Table(
                    position=RelativePosition(
                        vertical_anchor=vertical_anchor.TOP,
                        horizontal_anchor=horizontal_anchor.RIGHT,
                        top_bottom_ratio=0.05,
                        left_right_ratio=0.98,
                    ),
                    bg_color=color.rgba(15, 23, 42, 0.88),
                    frame_color=color.rgba(59, 130, 246, 0.55),
                    frame_width=1,
                    grid_color=color.rgba(51, 65, 85, 0.6),
                    grid_width=1,
                    text_color=color.WHITE,
                    font_size=11,
                )
            )
        opt_dash = dash_var.get()
        if opt_dash is not None:
            dash = opt_dash.value()
            if show_hud:
                dash.clear()
                tot_eval = win_count[0] + loss_count[0]
                wr_pct = (float(win_count[0]) / float(tot_eval) * 100.0) if tot_eval > 0 else 0.0
                net_r = (float(win_count[0]) * target_rr) - (float(loss_count[0]) * 1.0)

                dash.append(
                    TableRow(
                        [
                            TableCell('KAFX BLUEPRINT', text_color=color.WHITE, bg_color=c_hdr),
                            TableCell('LIVE COCKPIT [v6.2]', text_color=color.WHITE, bg_color=c_hdr),
                        ]
                    )
                )
                dash.append(
                    TableRow(
                        [
                            TableCell('Aset & Harga Live', text_color=c_muted),
                            TableCell(
                                asset_name + ' | ' + tf_desc + ' • ' + fmt_price(self.close[0], prec),
                                text_color=c_cyan,
                            ),
                        ]
                    )
                )
                dash.append(
                    TableRow(
                        [
                            TableCell('Aturan Span SOP', text_color=c_muted),
                            TableCell(
                                fmt_span(final_min_span, prec)
                                + ' - '
                                + fmt_span(final_max_span, prec)
                                + ' (k='
                                + str(final_k)
                                + ')',
                                text_color=color.WHITE,
                            ),
                        ]
                    )
                )

                span_valid_str = 'VALID' if is_valid_span else 'NOISE'
                dash.append(
                    TableRow(
                        [
                            TableCell('Span Kotak / Live', text_color=c_muted),
                            TableCell(
                                fmt_price(span, prec)
                                + ' ('
                                + span_valid_str
                                + ') | Live: '
                                + fmt_price(dev_span, prec),
                                text_color=c_green if is_valid_span else c_amber,
                            ),
                        ]
                    )
                )

                pct_pos = rel_pos * 100.0
                zone_str = ''
                zone_clr = c_muted
                if not is_inside_box:
                    zone_str = f'DI LUAR KOTAK ({pct_pos:.0f}%)'
                    zone_clr = c_muted
                elif rel_pos > 0.65:
                    zone_str = f'ATAP {pct_pos:.1f}% (BUY)'
                    zone_clr = c_green
                elif rel_pos < 0.35:
                    zone_str = f'LANTAI {pct_pos:.1f}% (SELL)'
                    zone_clr = c_red
                else:
                    zone_str = f'TENGAH {pct_pos:.1f}% (STRADDLE)'
                    zone_clr = c_cyan
                dash.append(
                    TableRow(
                        [
                            TableCell('Zona Routing Live', text_color=c_muted),
                            TableCell(zone_str, text_color=zone_clr),
                        ]
                    )
                )

                cur_risk = abs(trade_entry[0] - trade_sl[0]) if in_trade[0] else 0.0
                live_r = 0.0
                if in_trade[0] and cur_risk > 0.0:
                    if trade_side[0] == 1:
                        live_r = (self.close[0] - trade_entry[0]) / cur_risk
                    else:
                        live_r = (trade_entry[0] - self.close[0]) / cur_risk

                r_sign = '+' if live_r >= 0.0 else ''
                status_str = ''
                status_clr = c_muted
                if in_trade[0]:
                    side_txt = 'RUNNING BUY @' if trade_side[0] == 1 else 'RUNNING SELL @'
                    status_str = side_txt + fmt_price(trade_entry[0], prec) + f' ({r_sign}{live_r:.2f}R)'
                    status_clr = c_green if live_r >= 0.0 else c_amber
                elif p_buy_active[0] and p_sell_active[0]:
                    dist_b = max(0.0, p_buy_trigger[0] - self.close[0])
                    dist_s = max(0.0, self.close[0] - p_sell_trigger[0])
                    status_str = (
                        'STRADDLE (Up '
                        + fmt_price(dist_b, prec)
                        + ' | Dn '
                        + fmt_price(dist_s, prec)
                        + ')'
                    )
                    status_clr = c_cyan
                elif p_buy_active[0]:
                    dist_b = p_buy_trigger[0] - self.close[0]
                    status_str = (
                        'BUY STOP @'
                        + fmt_price(p_buy_trigger[0], prec)
                        + ' (Jarak: '
                        + fmt_price(dist_b, prec)
                        + ')'
                    )
                    status_clr = c_green
                elif p_sell_active[0]:
                    dist_s = self.close[0] - p_sell_trigger[0]
                    status_str = (
                        'SELL STOP @'
                        + fmt_price(p_sell_trigger[0], prec)
                        + ' (Jarak: '
                        + fmt_price(dist_s, prec)
                        + ')'
                    )
                    status_clr = c_red
                else:
                    if only_ny_open and not is_ny_allowed:
                        status_str = 'STANDBY (Luar Jam NY Open)'
                    elif is_rollover:
                        status_str = 'STANDBY (Jam Rollover)'
                    else:
                        status_str = 'STANDBY (Tunggu Kotak Valid)'
                    status_clr = c_muted

                dash.append(
                    TableRow(
                        [
                            TableCell('Aksi / Sinyal Live', text_color=c_muted),
                            TableCell(status_str, text_color=status_clr),
                        ]
                    )
                )

                sltp_str = '-'
                if in_trade[0]:
                    sltp_str = 'SL: ' + fmt_price(trade_sl[0], prec) + ' | TP: ' + fmt_price(trade_tp[0], prec)
                elif p_buy_active[0] and not p_sell_active[0]:
                    sltp_str = 'SL: ' + fmt_price(p_buy_sl[0], prec) + ' | TP: ' + fmt_price(p_buy_tp[0], prec)
                elif p_sell_active[0] and not p_buy_active[0]:
                    sltp_str = 'SL: ' + fmt_price(p_sell_sl[0], prec) + ' | TP: ' + fmt_price(p_sell_tp[0], prec)
                elif p_buy_active[0] and p_sell_active[0]:
                    sltp_str = (
                        'Buy @'
                        + fmt_price(p_buy_trigger[0], prec)
                        + ' / Sell @'
                        + fmt_price(p_sell_trigger[0], prec)
                    )
                dash.append(
                    TableRow(
                        [
                            TableCell('Rencana SL / TP', text_color=c_muted),
                            TableCell(sltp_str, text_color=color.WHITE),
                        ]
                    )
                )

                dash.append(
                    TableRow(
                        [
                            TableCell('Scoreboard', text_color=c_muted),
                            TableCell(
                                str(win_count[0]) + ' TP / ' + str(loss_count[0]) + ' SL',
                                text_color=color.WHITE,
                            ),
                        ]
                    )
                )

                net_sign = '+' if net_r >= 0.0 else ''
                wr_color = c_green if wr_pct >= 40.0 else c_red
                dash.append(
                    TableRow(
                        [
                            TableCell('Win Rate (Net R)', text_color=c_muted),
                            TableCell(
                                f'{wr_pct:.1f}% ({net_sign}{net_r:.1f} R)',
                                text_color=wr_color,
                            ),
                        ]
                    )
                )

                self.chart.draw(dash)
            else:
                self.chart.erase(dash)

    return plot.Background(color=color.RED(0.10) if is_rollover else color.TRANSPARENT)
