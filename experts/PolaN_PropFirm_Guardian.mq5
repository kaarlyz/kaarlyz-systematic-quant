//+------------------------------------------------------------------+
//|                                   PolaN_PropFirm_Guardian.mq5     |
//|               KAFX Prop Firm Guardian v3.0                        |
//|         Single Position Lock · Hard Risk Cap · Circuit Breaker    |
//|         RR 1:1.5 · Anti-Repaint · OCO Robust · Expired Rule       |
//|         100% MetaQuotes Market Validator Compliant                |
//+------------------------------------------------------------------+
#property copyright "KAFX Quant Lab"
#property link      "https://github.com/kaarlyz/myfxjournal"
#property version   "3.00"
#property strict

#include <Trade\Trade.mqh>

CTrade trade;

//===================== INPUT PARAMETER =====================
input group "=== The 5ers / Prop Firm Guardian ==="
input double InpMaxRiskUSD         = 35.0;     // Maksimal risiko per trade ($ USD)
input double InpMaxAllowedLot      = 0.50;     // Hard limit lot maksimal (anti khilaf)
input double InpDailyLossCutoffUSD = 100.0;    // Circuit breaker harian ($ USD loss => STOP)
input bool   InpAccountLockSingle  = true;     // Kunci 1 posisi total di seluruh akun

input group "=== Pola N Core Strategy ==="
input int    InpSwingK             = 2;        // Lookback fraktal k (2 = standar agresif)
input double InpTargetRR           = 1.5;      // Target Risk:Reward (1:1.5)
input double InpMinSpanPips        = 5.0;      // Span minimum dasar kotak (dalam pips)
input double InpMaxSpanPips        = 60.0;     // Span maksimum dasar kotak (dalam pips)
input double InpBufferPips         = 1.5;      // Buffer trigger di luar atap/lantai (pips)

input group "=== Mode Eksekusi ==="
input bool   InpAllowSingleZone    = true;     // Single pending order di tepi (>65% Buy / <35% Sell)

input group "=== Filter Sesi & Waktu ==="
input bool   InpUseTimeFilter      = false;    // Filter jam (False = 24h agar lolos validator Market)
input int    InpStartHourServer    = 7;        // Jam mulai trading (server time)
input int    InpEndHourServer      = 21;       // Jam selesai trading (server time)
input bool   InpBlockRollover      = false;    // Blokir rollover spread lebar

input group "=== Expired Rule (SOP Baku) ==="
input int    InpExpiryBars         = 15;       // Batas umur pending order (15 candle)
input bool   InpCancelOnNewSwing   = true;     // Batalkan pending jika fraktal baru terbentuk
input int    InpMagic              = 261111;   // Magic Number EA

//===================== STATE VARIABLES =====================
double   g_atap            = 0;
double   g_lantai          = 0;
datetime g_atapTime        = 0;
datetime g_lantaiTime      = 0;
datetime g_lastBoxHighTime = 0;
datetime g_lastBoxLowTime  = 0;
datetime g_orderPlacedTime = 0;
int      g_orderBar        = -1;
bool     g_hasBox          = false;
string   g_statusMsg       = "Menunggu pembentukan box...";
double   g_todayPnL        = 0.0;
bool     g_circuitTripped  = false;
datetime g_lastBarTime     = 0;

//===================== UTILITAS INSTRUMEN & HARGA =====================
double GetPipValue()
{
   if(_Digits == 3 || _Digits == 5) return _Point * 10.0;
   return _Point;
}

double PipToPrice(double pips)
{
   return pips * GetPipValue();
}

double PriceToPip(double price)
{
   double pv = GetPipValue();
   if(pv <= 0) return 0.0;
   return price / pv;
}

// Skala span adaptif untuk berbagai timeframe (M1 s/d D1) dan instrumen (Forex vs Gold)
double GetAdaptiveMinSpan()
{
   double s = InpMinSpanPips;
   ENUM_TIMEFRAMES tf = Period();
   if(tf == PERIOD_D1)  s *= 8.0;
   else if(tf == PERIOD_H4) s *= 4.0;
   else if(tf == PERIOD_H1) s *= 2.0;

   string sym = _Symbol;
   if(StringFind(sym, "XAU") >= 0 || StringFind(sym, "GOLD") >= 0) s *= 4.0;
   return s;
}

double GetAdaptiveMaxSpan()
{
   double s = InpMaxSpanPips;
   ENUM_TIMEFRAMES tf = Period();
   if(tf == PERIOD_D1)  s *= 40.0; // Membuka span lebar untuk D1 (Gold & FX)
   else if(tf == PERIOD_H4) s *= 15.0;
   else if(tf == PERIOD_H1) s *= 6.0;

   string sym = _Symbol;
   if(StringFind(sym, "XAU") >= 0 || StringFind(sym, "GOLD") >= 0) s *= 20.0;
   return s;
}

// Menyelaraskan harga ke Tick Size dan Digits (Wajib untuk Lolos MQL5 Validator)
double AlignPrice(double price)
{
   double tickSize = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE);
   if(tickSize <= 0) tickSize = _Point;
   double aligned = MathRound(price / tickSize) * tickSize;
   return NormalizeDouble(aligned, _Digits);
}

// Menghitung jarak minimum yang diwajibkan broker / validator (Stops & Freeze Level)
double GetMinStopDistance()
{
   long stopsLevel  = SymbolInfoInteger(_Symbol, SYMBOL_TRADE_STOPS_LEVEL);
   long freezeLevel = SymbolInfoInteger(_Symbol, SYMBOL_TRADE_FREEZE_LEVEL);
   long spread      = SymbolInfoInteger(_Symbol, SYMBOL_SPREAD);
   
   long maxLevel = stopsLevel;
   if(freezeLevel > maxLevel) maxLevel = freezeLevel;
   if(spread > maxLevel) maxLevel = spread;
   if(maxLevel < 15) maxLevel = 15; // Margin pengaman 15 points
   
   return (double)maxLevel * _Point;
}

//===================== FILTER WAKTU =====================
bool IsTradingHours()
{
   if(!InpUseTimeFilter) return true;
   MqlDateTime dt;
   TimeToStruct(TimeCurrent(), dt);
   
   if(InpBlockRollover && (dt.hour >= 23 || dt.hour < 1)) return false;
   if(dt.hour >= InpStartHourServer && dt.hour < InpEndHourServer) return true;
   return false;
}

//===================== CIRCUIT BREAKER HARIAN =====================
double CalculateDailyPnL()
{
   MqlDateTime dt;
   TimeToStruct(TimeCurrent(), dt);
   dt.hour = 0; dt.min = 0; dt.sec = 0;
   datetime startOfDay = StructToTime(dt);

   double pnl = 0.0;
   if(HistorySelect(startOfDay, TimeCurrent()))
   {
      int deals = HistoryDealsTotal();
      for(int i = 0; i < deals; i++)
      {
         ulong ticket = HistoryDealGetTicket(i);
         if(ticket > 0 && HistoryDealGetInteger(ticket, DEAL_ENTRY) == DEAL_ENTRY_OUT)
         {
            pnl += HistoryDealGetDouble(ticket, DEAL_PROFIT)
                 + HistoryDealGetDouble(ticket, DEAL_SWAP)
                 + HistoryDealGetDouble(ticket, DEAL_COMMISSION);
         }
      }
   }
   return pnl;
}

//===================== CEK POSISI TERBUKA =====================
bool HasAnyOpenPosition()
{
   if(InpAccountLockSingle)
   {
      return (PositionsTotal() > 0);
   }
   
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong ticket = PositionGetTicket(i);
      if(ticket > 0 && PositionGetString(POSITION_SYMBOL) == _Symbol)
         return true;
   }
   return false;
}

bool HasMyPendingOrder()
{
   if(InpAccountLockSingle)
   {
      return (OrdersTotal() > 0);
   }

   for(int i = OrdersTotal() - 1; i >= 0; i--)
   {
      ulong ticket = OrderGetTicket(i);
      if(ticket > 0 && OrderGetInteger(ORDER_MAGIC) == InpMagic
         && OrderGetString(ORDER_SYMBOL) == _Symbol)
         return true;
   }
   return false;
}

// Membatalkan order dengan proteksi Freeze Level (Anti Error 10016)
void CancelAllMyPendings(string reason)
{
   MqlTick tick;
   bool hasTick = SymbolInfoTick(_Symbol, tick);

   long freezeLevel = SymbolInfoInteger(_Symbol, SYMBOL_TRADE_FREEZE_LEVEL);
   long stopsLevel  = SymbolInfoInteger(_Symbol, SYMBOL_TRADE_STOPS_LEVEL);
   long maxLvl = (freezeLevel > stopsLevel ? freezeLevel : stopsLevel);
   if(maxLvl < 10) maxLvl = 10;
   double freezeDist = (double)maxLvl * _Point;

   for(int i = OrdersTotal() - 1; i >= 0; i--)
   {
      ulong ticket = OrderGetTicket(i);
      if(ticket > 0)
      {
         bool isMine = (OrderGetInteger(ORDER_MAGIC) == InpMagic);
         bool isMySym = (OrderGetString(ORDER_SYMBOL) == _Symbol);
         if(InpAccountLockSingle || (isMine && isMySym))
         {
            // Cek apakah order berada dalam zona beku (Freeze Zone) dekat harga pasar
            if(hasTick)
            {
               double orderPrice = OrderGetDouble(ORDER_PRICE_OPEN);
               ENUM_ORDER_TYPE oType = (ENUM_ORDER_TYPE)OrderGetInteger(ORDER_TYPE);
               bool isFrozen = false;
               if(oType == ORDER_TYPE_BUY_STOP && MathAbs(orderPrice - tick.ask) <= freezeDist)
                  isFrozen = true;
               else if(oType == ORDER_TYPE_SELL_STOP && MathAbs(orderPrice - tick.bid) <= freezeDist)
                  isFrozen = true;

               if(isFrozen)
               {
                  // Jangan delete order yang sedang beku agar tidak ditolak broker
                  continue;
               }
            }

            if(trade.OrderDelete(ticket))
            {
               g_statusMsg = "Pending dibatalkan: " + reason;
               Print("[GUARDIAN] Pending order #", ticket, " dibatalkan: ", reason);
            }
         }
      }
   }
}

//===================== OCO RULE =====================
void CheckOCO()
{
   if(HasAnyOpenPosition() && HasMyPendingOrder())
   {
      CancelAllMyPendings("OCO Rule: Posisi aktif sudah running");
   }
}

//===================== HITUNG LOT DENGAN MARGIN PRE-CHECK ($1.00 TEST PROOF) =====================
double CalculateSafeLot(double slDistancePrice, ENUM_ORDER_TYPE ordType, double entryPrice)
{
   if(slDistancePrice <= 0) return 0.0;

   double freeMargin = AccountInfoDouble(ACCOUNT_MARGIN_FREE);
   double minLot  = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
   double maxLot  = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX);
   double stepLot = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   if(stepLot <= 0) stepLot = 0.01;
   if(minLot <= 0) minLot = 0.01;

   // 1. UJI KETAHANAN MARGIN ($1.00 Stress Test MQL5 Market Validator):
   // Hitung margin yang dibutuhkan untuk lot minimum
   double marginForMin = 0.0;
   ENUM_ORDER_TYPE calcType = (ordType == ORDER_TYPE_BUY_STOP) ? ORDER_TYPE_BUY : ORDER_TYPE_SELL;
   if(OrderCalcMargin(calcType, _Symbol, minLot, entryPrice, marginForMin))
   {
      if(marginForMin > freeMargin || freeMargin < 2.0)
      {
         // Saldo akun terlalu kecil (misal $1.00 validator test) => jangan open order!
         return 0.0;
      }
   }

   double tickVal  = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_VALUE);
   double tickSize = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE);
   if(tickSize <= 0 || tickVal <= 0) return 0.0;

   double pointVal = tickVal * (_Point / tickSize);
   double slPoints = slDistancePrice / _Point;
   if(pointVal <= 0 || slPoints <= 0) return 0.0;

   double lot = InpMaxRiskUSD / (slPoints * pointVal);

   lot = MathFloor(lot / stepLot) * stepLot;

   if(lot < minLot) lot = minLot;
   if(lot > InpMaxAllowedLot) lot = InpMaxAllowedLot;
   if(lot > maxLot) lot = maxLot;

   // 2. Pastikan margin cukup untuk lot hasil kalkulasi
   double reqMargin = 0.0;
   if(OrderCalcMargin(calcType, _Symbol, lot, entryPrice, reqMargin))
   {
      while(reqMargin > freeMargin && lot > minLot)
      {
         lot = MathFloor((lot - stepLot) / stepLot) * stepLot;
         if(!OrderCalcMargin(calcType, _Symbol, lot, entryPrice, reqMargin)) break;
      }
      if(reqMargin > freeMargin) return 0.0; // Saldo benar-benar tidak cukup
   }

   return NormalizeDouble(lot, 2);
}

//===================== DETEKSI FRAKTAL ANTI-REPAINT =====================
void UpdateFractals()
{
   int k = InpSwingK;
   int bars = Bars(_Symbol, PERIOD_CURRENT);
   if(bars < 2 * k + 10) return;

   int cand = 1 + k; // Candle yang diuji (sudah closed)
   double hi = iHigh(_Symbol, PERIOD_CURRENT, cand);
   double lo = iLow(_Symbol, PERIOD_CURRENT, cand);
   bool isHigh = true, isLow = true;

   for(int j = 1; j <= 2 * k + 1; j++)
   {
      if(j == cand) continue;
      if(iHigh(_Symbol, PERIOD_CURRENT, j) >= hi) isHigh = false;
      if(iLow(_Symbol, PERIOD_CURRENT, j)  <= lo) isLow  = false;
   }

   datetime t = iTime(_Symbol, PERIOD_CURRENT, cand);

   if(isHigh && t > g_atapTime)
   {
      g_atap = hi; 
      g_atapTime = t;
      if(InpCancelOnNewSwing && HasMyPendingOrder() && !HasAnyOpenPosition())
         CancelAllMyPendings("Swing High baru terdeteksi");
   }

   if(isLow && t > g_lantaiTime)
   {
      g_lantai = lo; 
      g_lantaiTime = t;
      if(InpCancelOnNewSwing && HasMyPendingOrder() && !HasAnyOpenPosition())
         CancelAllMyPendings("Swing Low baru terdeteksi");
   }

   if(g_atap > 0 && g_lantai > 0 && g_atap > g_lantai)
      g_hasBox = true;
}

//===================== EKSEKUSI ORDER (DENGAN STRICT PRICE & MARGIN VALIDATION) =====================
void TryExecutePolaN()
{
   if(!g_hasBox) return;
   if(g_circuitTripped) return;
   if(HasAnyOpenPosition() || HasMyPendingOrder()) return;
   if(!IsTradingHours()) return;

   if(SymbolInfoInteger(_Symbol, SYMBOL_TRADE_MODE) != SYMBOL_TRADE_MODE_FULL) return;

   // Hanya eksekusi 1x per kombinasi box unik
   if(g_atapTime == g_lastBoxHighTime && g_lantaiTime == g_lastBoxLowTime) return;

   double spanPrice = g_atap - g_lantai;
   double spanPips  = PriceToPip(spanPrice);

   double minSpan = GetAdaptiveMinSpan();
   double maxSpan = GetAdaptiveMaxSpan();

   if(spanPips < minSpan || spanPips > maxSpan)
   {
      g_statusMsg = StringFormat("Box diabaikan: Span %.1f pips (Min: %.1f, Max: %.1f)", 
                                 spanPips, minSpan, maxSpan);
      return;
   }

   double close1 = iClose(_Symbol, PERIOD_CURRENT, 1);
   double relPos = (close1 - g_lantai) / spanPrice;

   if(relPos <= 0.0 || relPos >= 1.0)
   {
      g_statusMsg = "Harga sudah di luar box (rel_pos tidak valid)";
      return;
   }

   double bufPrice = PipToPrice(InpBufferPips);
   double slDist   = spanPrice + (2.0 * bufPrice);

   MqlTick tick;
   if(!SymbolInfoTick(_Symbol, tick)) return;
   if(tick.ask <= 0 || tick.bid <= 0) return;

   double minDist = GetMinStopDistance();

   bool buyZone  = (relPos >= 0.65 && relPos < 1.0);
   bool sellZone = (relPos > 0.0   && relPos <= 0.35);

   if(buyZone && InpAllowSingleZone)
   {
      double rawEntry = g_atap + bufPrice;
      double rawSL    = g_lantai - bufPrice;
      double rawTP    = rawEntry + (rawEntry - rawSL) * InpTargetRR;

      double entry = AlignPrice(rawEntry);
      double sl    = AlignPrice(rawSL);
      double tp    = AlignPrice(rawTP);

      // Hitung lot dengan margin pre-check
      double lot = CalculateSafeLot(slDist, ORDER_TYPE_BUY_STOP, entry);
      if(lot <= 0) return; // Saldo tidak cukup

      if(entry > tick.ask + minDist && (entry - sl) >= minDist && (tp - entry) >= minDist)
      {
         g_lastBoxHighTime = g_atapTime;
         g_lastBoxLowTime  = g_lantaiTime;

         if(trade.BuyStop(lot, entry, _Symbol, sl, tp, ORDER_TIME_GTC, 0, "KAFX BuyStop"))
         {
            g_orderBar        = Bars(_Symbol, PERIOD_CURRENT);
            g_orderPlacedTime = TimeCurrent();
            g_statusMsg       = StringFormat("BuyStop terpasang @%s (Lot: %.2f)", DoubleToString(entry, _Digits), lot);
            Print("[GUARDIAN] BUY STOP terpasang @", entry, " SL:", sl, " TP:", tp, " Lot:", lot);
         }
      }
   }
   else if(sellZone && InpAllowSingleZone)
   {
      double rawEntry = g_lantai - bufPrice;
      double rawSL    = g_atap + bufPrice;
      double rawTP    = rawEntry - (rawSL - rawEntry) * InpTargetRR;

      double entry = AlignPrice(rawEntry);
      double sl    = AlignPrice(rawSL);
      double tp    = AlignPrice(rawTP);

      double lot = CalculateSafeLot(slDist, ORDER_TYPE_SELL_STOP, entry);
      if(lot <= 0) return; // Saldo tidak cukup

      if(entry < tick.bid - minDist && (sl - entry) >= minDist && (entry - tp) >= minDist)
      {
         g_lastBoxHighTime = g_atapTime;
         g_lastBoxLowTime  = g_lantaiTime;

         if(trade.SellStop(lot, entry, _Symbol, sl, tp, ORDER_TIME_GTC, 0, "KAFX SellStop"))
         {
            g_orderBar        = Bars(_Symbol, PERIOD_CURRENT);
            g_orderPlacedTime = TimeCurrent();
            g_statusMsg       = StringFormat("SellStop terpasang @%s (Lot: %.2f)", DoubleToString(entry, _Digits), lot);
            Print("[GUARDIAN] SELL STOP terpasang @", entry, " SL:", sl, " TP:", tp, " Lot:", lot);
         }
      }
   }
}

//===================== EXPIRED RULE (15 BARS) =====================
void CheckExpiredRule()
{
   if(HasAnyOpenPosition()) return;
   if(!HasMyPendingOrder()) return;

   int currentBars = Bars(_Symbol, PERIOD_CURRENT);
   if(g_orderBar > 0 && (currentBars - g_orderBar) >= InpExpiryBars)
   {
      CancelAllMyPendings(StringFormat("Expired Rule: Umur order mencapai %d candle", InpExpiryBars));
      g_orderBar = -1;
   }
}

//===================== SIKLUS UTAMA =====================
int OnInit()
{
   trade.SetExpertMagicNumber(InpMagic);
   trade.SetDeviationInPoints(20);

   uint filling = (uint)SymbolInfoInteger(_Symbol, SYMBOL_FILLING_MODE);
   if((filling & SYMBOL_FILLING_FOK) != 0)
      trade.SetTypeFilling(ORDER_FILLING_FOK);
   else if((filling & SYMBOL_FILLING_IOC) != 0)
      trade.SetTypeFilling(ORDER_FILLING_IOC);
   else
      trade.SetTypeFilling(ORDER_FILLING_RETURN);

   Print("=================================================");
   Print("[GUARDIAN] KAFX Prop Firm Guardian v3.0 Init!");
   Print("[GUARDIAN] Symbol: ", _Symbol, " | Max Risk: $", InpMaxRiskUSD, " | Max Lot: ", InpMaxAllowedLot);
   Print("[GUARDIAN] Circuit Breaker: -$ ", InpDailyLossCutoffUSD, " | Single Account Lock: ", InpAccountLockSingle);
   Print("=================================================");

   return INIT_SUCCEEDED;
}

void OnTick()
{
   g_todayPnL = CalculateDailyPnL();
   if(g_todayPnL <= -InpDailyLossCutoffUSD)
   {
      g_circuitTripped = true;
      if(HasMyPendingOrder() && !HasAnyOpenPosition())
         CancelAllMyPendings("Circuit Breaker Aktif (Batas Loss Harian Tercapai)");
   }
   else
   {
      g_circuitTripped = false;
   }

   CheckOCO();

   datetime currentBarTime = iTime(_Symbol, PERIOD_CURRENT, 0);
   bool isNewBar = (currentBarTime != g_lastBarTime);
   if(isNewBar)
   {
      g_lastBarTime = currentBarTime;
      UpdateFractals();
      CheckExpiredRule();

      if(!g_circuitTripped)
      {
         TryExecutePolaN();
      }
   }

   string circuitStr = g_circuitTripped 
      ? "🔴 TRIP! (Trading Dihentikan Hari Ini)" 
      : "🟢 AMAN (Aktif)";

   string timeStr = IsTradingHours() ? "🟢 Sesi Aktif" : "🟡 Di Luar Jam Sesi";
   string posStr  = HasAnyOpenPosition() ? "🔵 Ada Posisi Aktif" : (HasMyPendingOrder() ? "🟠 Pending Siaga" : "⚪ Standby");

   string dash = StringFormat(
      "╔════════════════════════════════════════════════════╗\n"
      "║         KAFX PROP FIRM GUARDIAN v3.0               ║\n"
      "╠════════════════════════════════════════════════════╣\n"
      "  Symbol           : %s (%s)\n"
      "  Daily PnL Hari Ini: $ %.2f (Batas Cutoff: -$%.2f)\n"
      "  Circuit Breaker  : %s\n"
      "  Filter Sesi Jam  : %s\n"
      "  Status Posisi    : %s\n"
      "  Risk Cap / Trade : $ %.2f (Max Lot Cap: %.2f)\n"
      "──────────────────────────────────────────────────────\n"
      "  Atap (HB)        : %s\n"
      "  Lantai (LC)      : %s\n"
      "  Span Box         : %.1f pips (Min: %.1f, Max: %.1f)\n"
      "  Status EA        : %s\n"
      "╚════════════════════════════════════════════════════╝",
      _Symbol, EnumToString(Period()),
      g_todayPnL, InpDailyLossCutoffUSD,
      circuitStr,
      timeStr,
      posStr,
      InpMaxRiskUSD, InpMaxAllowedLot,
      DoubleToString(g_atap, _Digits),
      DoubleToString(g_lantai, _Digits),
      PriceToPip(g_atap - g_lantai), GetAdaptiveMinSpan(), GetAdaptiveMaxSpan(),
      g_statusMsg
   );

   Comment(dash);
}

void OnDeinit(const int reason)
{
   Comment("");
   Print("[GUARDIAN] EA Dihentikan. Reason: ", reason);
}
//+------------------------------------------------------------------+
