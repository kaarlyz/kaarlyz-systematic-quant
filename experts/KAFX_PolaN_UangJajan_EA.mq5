//+------------------------------------------------------------------+
//|                                     KAFX_PolaN_UangJajan_EA.mq5   |
//|                 KAFX Pola N Baku - Mesin Uang Jajan Pro v7.3     |
//|         Spesialis M1 Scalper: Tight Span $0.5 - $2.0             |
//|         SL 20k · Trigger 25k -> Lock 20k · Trailing $0.50        |
//+------------------------------------------------------------------+
#property copyright "KAFX Quantitative Lab"
#property link      "https://t.me/rainraina_bot"
#property version   "7.30"
#property strict

#include <Trade\Trade.mqh>
#include <Trade\PositionInfo.mqh>
#include <Trade\OrderInfo.mqh>

CTrade         trade;
CPositionInfo  posInfo;
COrderInfo     orderInfo;

//===================== INPUT PARAMETER =====================
enum ENUM_ENGINE_MODE
{
   MODE_LOCK_DAN_TRAIL     = 0, // Mode Lock BE+ 20k @ 25k + Trailing Stop (Rekomendasi Cuan)
   MODE_SOP_BAKU_TARGET_RR = 1  // Mode SOP Baku Murni (Fixed RR 1:1.5)
};

input group  "=== 0. AUTO-DETECTION BLUEPRINT (SOP BAKU) ==="
input bool             InpAutoDetect       = true;                    // Aktifkan Auto-Detect Pair & Timeframe (Matrix Blueprint)

input group  "=== 1. PENGATURAN MODE TRADING ==="
input ENUM_ENGINE_MODE InpEngineMode       = MODE_LOCK_DAN_TRAIL;     // Mode Eksekusi Utama
input double           InpFixedLot         = 0.01;                    // Ukuran Lot Transaksi (0.01 Standar)
input double           InpKursIDR          = 18000.0;                 // Kurs Rupiah per USD
input bool             InpSingleTrade      = true;                    // Mode Single Trade (Hanya 1 Posisi)
input int              InpMaxOpenPositions = 3;                       // Maksimal Posisi Terbuka (Jika Multi-Trade)

input group  "=== 2. KALKULASI SL & LOCK PROFIT (RUPIAH IDR) ==="
input double           InpSL_IDR           = 20000.0;                 // Batas Maksimal SL Awal (Rupiah, Rp 20.000)
input bool             InpUseBELock        = true;                    // Aktifkan Lock BE+ Otomatis
input double           InpBETriggerIDR     = 25000.0;                 // Syarat Floating Profit untuk Lock (Rp 25.000)
input double           InpBELockIDR        = 20000.0;                 // Nilai Profit yang Dikunci BE+ (Rp 20.000)
input double           InpTargetRR         = 1.5;                     // Target Minimal RR Baku (1.5x dari SL = Rp 30.000)
input double           InpTakeProfitIDR    = 0.0;                     // Target TP Tertentu (0 = Otomatis 1.5x RR)
input bool             InpUseTrailingTrail = true;                    // Aktifkan Trailing Stop Setelah Kunci 20k (Rekomendasi: True)
input double           InpTrailingIDR      = 9000.0;                  // Jarak Trailing Lanjutan (Rp 9.000 = $0.50 USD)
input bool             InpBlueprintBE_Trail = false;                  // [Blueprint] Aktifkan BE & Trailing Berbasis R
input double           InpBP_BETriggerR    = 0.8;                     // [Blueprint] Trigger BE Lock (kelipatan R, 0=Off)
input double           InpBP_BELockR       = 0.1;                     // [Blueprint] Profit Dikunci saat BE (kelipatan R)
input double           InpBP_TrailDistR    = 0.5;                     // [Blueprint] Jarak Trailing Stop (kelipatan R, 0=Off)

input group  "=== 3. STRATEGI POLA N M1 TIGHT SPAN (RAPAT & RESPONSIF) ==="
input int              InpSwingK           = 2;                       // Lookback Fraktal k (2 = Baku M1)
input double           InpMinSpanUSD       = 0.50;                    // Min Span Kotak ($0.50 USD = Rp 9.000)
input double           InpMaxSpanUSD       = 2.00;                    // Max Span Kotak ($2.00 USD = Rp 36.000, Rapat & Responsif)
input double           InpBufferUSD        = 0.10;                    // Buffer Trigger / SL ($ / Poin)
input bool             InpBufOnEntry       = false;                   // Pakai Buffer di Harga Entry (False = Persis PDF & TV)

input group  "=== 4. ZONE ROUTING & EXPIRED RULE ==="
input bool             InpAllowStraddle    = false;                   // Izinkan Straddle OCO (False = Single Order 50%)
input int              InpExpiryBars       = 15;                      // Batas Maksimal Lilin Menunggu
input bool             InpCancelNewSwing   = false;                   // Batalkan Order Saat Ada Swing Baru (False = Tunggu Breakout)

input group  "=== 5. FILTER JAM BURSA & SPREAD ==="
input bool             InpUseHourFilter    = false;                   // Aktifkan Filter Jam Bursa (False = 24 Jam Full)
input bool             InpBlockRollover    = true;                    // Blokir Jam Rollover Subuh (21-23 UTC / 04-06 WIB)
input int              InpStartHourUTC     = 4;                       // Jam Mulai Trading (UTC: 04 UTC = 11 WIB)
input int              InpEndHourUTC       = 20;                      // Jam Selesai Trading (UTC: 20 UTC = 03 WIB)
input int              InpMaxSpreadPoints  = 25;                      // Batas Maksimal Spread (Points, Filter Buka Pasar)

input group  "=== 6. TARGET UANG JAJAN & LIMIT HARIAN ==="
input double           InpDailyProfitUSD   = 0.0;                     // Target Cuan Harian ($ USD, 0 = Nonaktif/Unlimited)
input double           InpDailyMaxLossUSD  = 0.0;                     // Batas Rugi Harian ($ USD, 0 = Nonaktif/Unlimited)

input group  "=== 7. IDENTITAS & VISUAL GUI ==="
input int              InpMagic            = 20261122;                // Magic Number EA
enum ENUM_HUD_POS
{
   HUD_TOP_LEFT     = 0, // Pojok Kiri Atas (Rekomendasi & Bersih)
   HUD_BOTTOM_LEFT  = 1, // Pojok Kiri Bawah
   HUD_TOP_RIGHT    = 2, // Pojok Kanan Atas
   HUD_BOTTOM_RIGHT = 3  // Pojok Kanan Bawah
};
input ENUM_HUD_POS     InpHUDPosition      = HUD_TOP_LEFT;            // Posisi Tampilan Dashboard HUD
input bool             InpShowHUD          = true;                    // Tampilkan On-Chart HUD Dashboard
input bool             InpDrawVisualChart  = true;                    // Gambar Kotak Pola N & Garis Trailing di Chart

//===================== VARIABEL AUTO-DETEKSI BLUEPRINT =====================
double   g_calcMinSpan     = 0.50;
double   g_calcMaxSpan     = 2.00;
double   g_calcBuffer      = 0.10;
int      g_calcK           = 2;
string   g_assetDesc       = "Universal";

void CalibrateBlueprint()
{
   if(!InpAutoDetect)
   {
      g_calcMinSpan = InpMinSpanUSD;
      g_calcMaxSpan = InpMaxSpanUSD;
      g_calcBuffer  = InpBufferUSD;
      g_calcK       = InpSwingK;
      g_assetDesc   = "Manual";
      return;
   }

   string sym = _Symbol;
   StringToUpper(sym);
   bool isGold   = (StringFind(sym, "XAU") >= 0 || StringFind(sym, "GOLD") >= 0);
   bool isNasdaq = (StringFind(sym, "NAS") >= 0 || StringFind(sym, "US100") >= 0 || StringFind(sym, "NDX") >= 0 || StringFind(sym, "USTEC") >= 0);
   ENUM_TIMEFRAMES p = Period();

   if(isGold)
   {
      g_assetDesc = "XAUUSD";
      if(p == PERIOD_M1)       { g_calcMinSpan = 0.50; g_calcMaxSpan = 18.0; g_calcBuffer = 0.20; g_calcK = 2; }
      else if(p == PERIOD_M5)  { g_calcMinSpan = 2.00; g_calcMaxSpan = 25.0; g_calcBuffer = 0.35; g_calcK = 2; }
      else if(p == PERIOD_M15) { g_calcMinSpan = 4.00; g_calcMaxSpan = 32.0; g_calcBuffer = 0.50; g_calcK = 3; }
      else if(p == PERIOD_M30) { g_calcMinSpan = 8.00; g_calcMaxSpan = 50.0; g_calcBuffer = 0.50; g_calcK = 3; }
      else if(p == PERIOD_H1)  { g_calcMinSpan = 15.0; g_calcMaxSpan = 80.0; g_calcBuffer = 1.00; g_calcK = 3; }
      else                     { g_calcMinSpan = 25.0; g_calcMaxSpan = 80.0; g_calcBuffer = 2.00; g_calcK = 2; }
   }
   else if(isNasdaq)
   {
      g_assetDesc = "NAS100";
      if(p == PERIOD_M1)       { g_calcMinSpan = 8.0;  g_calcMaxSpan = 75.0;  g_calcBuffer = 1.0; g_calcK = 2; }
      else if(p == PERIOD_M5)  { g_calcMinSpan = 15.0; g_calcMaxSpan = 90.0;  g_calcBuffer = 1.5; g_calcK = 2; }
      else if(p == PERIOD_M15) { g_calcMinSpan = 25.0; g_calcMaxSpan = 120.0; g_calcBuffer = 2.0; g_calcK = 3; }
      else if(p == PERIOD_M30) { g_calcMinSpan = 40.0; g_calcMaxSpan = 180.0; g_calcBuffer = 2.5; g_calcK = 3; }
      else                     { g_calcMinSpan = 60.0; g_calcMaxSpan = 250.0; g_calcBuffer = 3.0; g_calcK = 3; }
   }
   else
   {
      g_assetDesc   = sym;
      g_calcMinSpan = InpMinSpanUSD;
      g_calcMaxSpan = InpMaxSpanUSD;
      g_calcBuffer  = InpBufferUSD;
      g_calcK       = InpSwingK;
   }
}

//===================== VARIABEL GLOBAL =====================
double   g_atap            = 0.0;
double   g_lantai          = 0.0;
datetime g_atapTime        = 0;
datetime g_lantaiTime      = 0;
datetime g_lastBoxHighTime = 0;
datetime g_lastBoxLowTime  = 0;
int      g_orderBar        = -1;
bool     g_hasBox          = false;

// State Eksekusi Posisi
double   g_peakPrice       = 0.0;
bool     g_beLocked        = false;
bool     g_trailingActive  = false;
double   g_activeTrailSL   = 0.0;
string   g_statusText      = "STANDBY (MENUNGGU POLA N M1)";

// Identitas Objek Chart
#define PREFIX_BOX  "KAFX_Box_"
#define PREFIX_GUI  "KAFX_HUD_"
#define PREFIX_LINE "KAFX_TrailLine_"

//===================== HELPER NORMALISASI HARGA & LOT =====================
double NormPrice(double price)
{
   double tickSize = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE);
   if(tickSize > 0.0)
      price = MathRound(price / tickSize) * tickSize;
   return NormalizeDouble(price, _Digits);
}

double NormLot(double lot)
{
   double minLot  = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
   double maxLot  = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX);
   double stepLot = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   if(stepLot > 0.0)
      lot = MathRound(lot / stepLot) * stepLot;
   if(lot < minLot) lot = minLot;
   if(lot > maxLot && maxLot > 0.0) lot = maxLot;
   return NormalizeDouble(lot, 2);
}

//===================== HELPER STATUS =====================
int CountOpenPositions()
{
   int cnt = 0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      if(posInfo.SelectByIndex(i))
      {
         if(posInfo.Magic() == InpMagic && posInfo.Symbol() == _Symbol)
            cnt++;
      }
   }
   return cnt;
}

bool HasOpenPosition()
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      if(posInfo.SelectByIndex(i))
      {
         if(posInfo.Magic() == InpMagic && posInfo.Symbol() == _Symbol)
            return true;
      }
   }
   return false;
}

bool HasPendingOrder()
{
   for(int i = OrdersTotal() - 1; i >= 0; i--)
   {
      if(orderInfo.SelectByIndex(i))
      {
         if(orderInfo.Magic() == InpMagic && orderInfo.Symbol() == _Symbol)
            return true;
      }
   }
   return false;
}

void DeleteMyPendings(string reason)
{
   bool allDeleted = true;
   for(int i = OrdersTotal() - 1; i >= 0; i--)
   {
      if(orderInfo.SelectByIndex(i))
      {
         if(orderInfo.Magic() == InpMagic && orderInfo.Symbol() == _Symbol)
         {
            if(!trade.OrderDelete(orderInfo.Ticket()))
            {
               allDeleted = false;
            }
            else
            {
               Print("[EXPIRED RULE] ", reason, " (Ticket #", orderInfo.Ticket(), ")");
            }
         }
      }
   }
   if(allDeleted)
      g_orderBar = -1;
}

void CheckOCO()
{
   if(HasOpenPosition() && HasPendingOrder())
   {
      for(int i = OrdersTotal() - 1; i >= 0; i--)
      {
         if(orderInfo.SelectByIndex(i))
         {
            if(orderInfo.Magic() == InpMagic && orderInfo.Symbol() == _Symbol)
            {
               trade.OrderDelete(orderInfo.Ticket());
               Print("[OCO RULE] Posisi aktif terbuka. Pending order pasangan dibatalkan.");
            }
         }
      }
   }
}

bool IsTimeAllowed()
{
   if(!InpUseHourFilter) return true;
   MqlDateTime dt;
   TimeToStruct(TimeCurrent(), dt);
   
   if(InpBlockRollover && (dt.hour >= 21 && dt.hour < 23))
      return false; // Jam rollover 21:00-23:00 UTC (04:00-06:00 WIB)
      
   if(dt.hour >= InpStartHourUTC && dt.hour <= InpEndHourUTC)
      return true;
      
   return false;
}

double GetTodayPnL()
{
   datetime startOfDay = iTime(_Symbol, PERIOD_D1, 0);
   HistorySelect(startOfDay, TimeCurrent());
   double pnl = 0.0;
   for(int i = HistoryDealsTotal() - 1; i >= 0; i--)
   {
      ulong ticket = HistoryDealGetTicket(i);
      if(ticket > 0)
      {
         if(HistoryDealGetInteger(ticket, DEAL_MAGIC) == InpMagic && 
            HistoryDealGetString(ticket, DEAL_SYMBOL) == _Symbol)
         {
            pnl += HistoryDealGetDouble(ticket, DEAL_PROFIT) + 
                   HistoryDealGetDouble(ticket, DEAL_COMMISSION) + 
                   HistoryDealGetDouble(ticket, DEAL_SWAP);
         }
      }
   }
   return pnl;
}

//===================== FRAKTAL SWING (k=2) =====================
void UpdateSwings()
{
   CalibrateBlueprint();
   int k = g_calcK;
   int bars = Bars(_Symbol, PERIOD_CURRENT);
   if(bars < 2 * k + 10) return;

   int cand = 1 + k;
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
      if(InpCancelNewSwing && HasPendingOrder() && !HasOpenPosition())
         DeleteMyPendings("Swing High Baru Terbentuk");
   }
   if(isLow && t > g_lantaiTime)
   {
      g_lantai = lo;
      g_lantaiTime = t;
      if(InpCancelNewSwing && HasPendingOrder() && !HasOpenPosition())
         DeleteMyPendings("Swing Low Baru Terbentuk");
   }

   if(g_atap > 0 && g_lantai > 0 && g_atap > g_lantai)
      g_hasBox = true;
}

//===================== EKSEKUSI PENDING ORDER (ZONE ROUTING M1) =====================
void TryPlaceOrder()
{
   if(!g_hasBox) return;
   if(InpSingleTrade)
   {
      if(HasOpenPosition() || HasPendingOrder()) return;
   }
   else
   {
      if(CountOpenPositions() >= InpMaxOpenPositions || HasPendingOrder()) return;
   }
   if(!IsTimeAllowed()) return;

   long curSpread = SymbolInfoInteger(_Symbol, SYMBOL_SPREAD);
   if(curSpread > InpMaxSpreadPoints)
   {
      g_statusText = "[SPREAD TINGGI] " + IntegerToString(curSpread) + " pts (Skip)";
      return;
   }

   double todayPnL = GetTodayPnL();
   if(InpDailyProfitUSD > 0 && todayPnL >= InpDailyProfitUSD)
   {
      g_statusText = "[TARGET TERCAPAI] Cuan: +$" + DoubleToString(todayPnL, 2);
      return;
   }
   if(InpDailyMaxLossUSD > 0 && todayPnL <= -InpDailyMaxLossUSD)
   {
      g_statusText = "[STOP HARIAN] Loss: -$" + DoubleToString(MathAbs(todayPnL), 2);
      return;
   }

   if(g_atapTime == g_lastBoxHighTime && g_lantaiTime == g_lastBoxLowTime) return;

   CalibrateBlueprint();
   double span = g_atap - g_lantai;
   if(span < g_calcMinSpan || span > g_calcMaxSpan) return;

   double close1 = iClose(_Symbol, PERIOD_CURRENT, 1);
   double rel = (close1 - g_lantai) / span;
   if(rel <= 0.0 || rel >= 1.0) return;

   g_lastBoxHighTime = g_atapTime;
   g_lastBoxLowTime  = g_lantaiTime;

   double buf = g_calcBuffer;
   double entryBuf = InpBufOnEntry ? buf : 0.0;
   double lot = NormLot(InpFixedLot);

   if(InpEngineMode == MODE_SOP_BAKU_TARGET_RR)
   {
      // SOP BAKU BLUEPRINT ASLI: Zone Routing 65% / 35% & SL Kotak Seberang
      bool buyZone  = (rel > 0.65);
      bool sellZone = (rel < 0.35);

      if(buyZone)
      {
         double entry = NormPrice(g_atap + entryBuf);
         double sl    = NormPrice(g_lantai - buf); // Lantai kotak konsolidasi seberang!
         double risk  = entry - sl;
         double tp    = NormPrice(entry + (risk * InpTargetRR));

         if(trade.BuyStop(lot, entry, _Symbol, sl, tp, ORDER_TIME_GTC, 0, "KAFX Blueprint Buy"))
         {
            g_orderBar = Bars(_Symbol, PERIOD_CURRENT);
            g_statusText = "BUY STOP BLUEPRINT (>65%)";
            Print("[BLUEPRINT] BUY STOP terpasang @", entry, " SL:", sl, " TP:", tp, " (Risk: ", DoubleToString(risk, 2), " | RR: ", InpTargetRR, ")");
         }
      }
      else if(sellZone)
      {
         double entry = NormPrice(g_lantai - entryBuf);
         double sl    = NormPrice(g_atap + buf); // Atap kotak konsolidasi seberang!
         double risk  = sl - entry;
         double tp    = NormPrice(entry - (risk * InpTargetRR));

         if(trade.SellStop(lot, entry, _Symbol, sl, tp, ORDER_TIME_GTC, 0, "KAFX Blueprint Sell"))
         {
            g_orderBar = Bars(_Symbol, PERIOD_CURRENT);
            g_statusText = "SELL STOP BLUEPRINT (<35%)";
            Print("[BLUEPRINT] SELL STOP terpasang @", entry, " SL:", sl, " TP:", tp, " (Risk: ", DoubleToString(risk, 2), " | RR: ", InpTargetRR, ")");
         }
      }
      else if(InpAllowStraddle)
      {
         double eB = NormPrice(g_atap + entryBuf);
         double slB = NormPrice(g_lantai - buf);
         double riskB = eB - slB;
         double tpB = NormPrice(eB + (riskB * InpTargetRR));

         double eS = NormPrice(g_lantai - entryBuf);
         double slS = NormPrice(g_atap + buf);
         double riskS = slS - eS;
         double tpS = NormPrice(eS - (riskS * InpTargetRR));

         bool okB = trade.BuyStop(lot, eB, _Symbol, slB, tpB, ORDER_TIME_GTC, 0, "KAFX Blueprint Straddle B");
         bool okS = trade.SellStop(lot, eS, _Symbol, slS, tpS, ORDER_TIME_GTC, 0, "KAFX Blueprint Straddle S");
         if(okB || okS)
         {
            g_orderBar = Bars(_Symbol, PERIOD_CURRENT);
            g_statusText = "STRADDLE BLUEPRINT (35%-65%)";
         }
      }
   }
   else
   {
      // MODE UANG JAJAN (Lock & Trail)
      double slDistanceUSD = InpSL_IDR / InpKursIDR; // default: 20000 / 18000 = .1111 USD
      double tpDistanceUSD = (InpTakeProfitIDR > 0) ? (InpTakeProfitIDR / InpKursIDR) : (slDistanceUSD * InpTargetRR);

      bool buyZone  = InpAllowStraddle ? (rel > 0.65) : (rel >= 0.50);
      bool sellZone = InpAllowStraddle ? (rel < 0.35) : (rel < 0.50);

      if(buyZone)
      {
         double entry = g_atap + buf;
         double sl    = entry - slDistanceUSD; // SL PERSIS RP 20.000 (.11)
         double tp    = entry + tpDistanceUSD;

         if(trade.BuyStop(lot, entry, _Symbol, sl, tp, ORDER_TIME_GTC, 0, "KAFX BuyStop"))
         {
            g_orderBar = Bars(_Symbol, PERIOD_CURRENT);
            g_statusText = "BUY STOP UANG JAJAN";
            Print("[UANG JAJAN] BUY STOP terpasang @", entry, " SL:", sl, " (-Rp ", InpSL_IDR, ") TP:", tp);
         }
      }
      else if(sellZone)
      {
         double entry = g_lantai - buf;
         double sl    = entry + slDistanceUSD; // SL PERSIS RP 20.000 (.11)
         double tp    = entry - tpDistanceUSD;

         if(trade.SellStop(lot, entry, _Symbol, sl, tp, ORDER_TIME_GTC, 0, "KAFX SellStop"))
         {
            g_orderBar = Bars(_Symbol, PERIOD_CURRENT);
            g_statusText = "SELL STOP UANG JAJAN";
            Print("[UANG JAJAN] SELL STOP terpasang @", entry, " SL:", sl, " (-Rp ", InpSL_IDR, ") TP:", tp);
         }
      }
      else if(InpAllowStraddle)
      {
         double eB = g_atap + buf;
         double slB = eB - slDistanceUSD;
         double tpB = eB + tpDistanceUSD;

         double eS = g_lantai - buf;
         double slS = eS + slDistanceUSD;
         double tpS = eS - tpDistanceUSD;

         bool okB = trade.BuyStop(lot, eB, _Symbol, slB, tpB, ORDER_TIME_GTC, 0, "KAFX Straddle B");
         bool okS = trade.SellStop(lot, eS, _Symbol, slS, tpS, ORDER_TIME_GTC, 0, "KAFX Straddle S");
         if(okB || okS)
         {
            g_orderBar = Bars(_Symbol, PERIOD_CURRENT);
            g_statusText = "STRADDLE OCO TERPASANG (35%-65%)";
            Print("[UANG JAJAN] STRADDLE OCO terpasang di tengah kotak");
         }
      }
   }
}
//===================== ENGINE MANAGEMENT POSISI (BE LOCK 20K + TRAILING) =====================
void ManageActivePositions()
{
   if(InpEngineMode == MODE_SOP_BAKU_TARGET_RR)
   {
      if(!InpBlueprintBE_Trail || InpTargetRR <= 0.0) return;

      double stopLevel = SymbolInfoInteger(_Symbol, SYMBOL_TRADE_STOPS_LEVEL) * _Point;
      double tickSize  = MathMax(_Point, SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE));

      for(int i = PositionsTotal() - 1; i >= 0; i--)
      {
         if(posInfo.SelectByIndex(i))
         {
            if(posInfo.Magic() == InpMagic && posInfo.Symbol() == _Symbol)
            {
               ulong ticket = posInfo.Ticket();
               double openPrice = posInfo.PriceOpen();
               double curPrice  = posInfo.PriceCurrent();
               double curSL     = posInfo.StopLoss();
               double curTP     = posInfo.TakeProfit();
               if(curTP <= 0.0) continue;

               double riskDist = MathAbs(curTP - openPrice) / InpTargetRR;
               if(riskDist <= 0.0) continue;
               double minStep = MathMax(tickSize, riskDist * 0.05);
               ENUM_POSITION_TYPE type = posInfo.PositionType();

               if(type == POSITION_TYPE_BUY)
               {
                  double floatDist = curPrice - openPrice;
                  double targetSL = curSL;
                  if(InpBP_BETriggerR > 0.0 && floatDist >= riskDist * InpBP_BETriggerR)
                  {
                     double beSL = NormPrice(openPrice + riskDist * InpBP_BELockR);
                     if(beSL > targetSL) targetSL = beSL;
                  }
                  if(InpBP_TrailDistR > 0.0 && floatDist >= riskDist * (InpBP_BETriggerR > 0.0 ? InpBP_BETriggerR : 0.8))
                  {
                     double trSL = NormPrice(curPrice - riskDist * InpBP_TrailDistR);
                     if(trSL > targetSL) targetSL = trSL;
                  }
                  if(targetSL > curSL + minStep && (curPrice - targetSL) > stopLevel + tickSize)
                  {
                     trade.PositionModify(ticket, targetSL, curTP);
                  }
               }
               else if(type == POSITION_TYPE_SELL)
               {
                  double floatDist = openPrice - curPrice;
                  double targetSL = curSL;
                  if(InpBP_BETriggerR > 0.0 && floatDist >= riskDist * InpBP_BETriggerR)
                  {
                     double beSL = NormPrice(openPrice - riskDist * InpBP_BELockR);
                     if(targetSL == 0.0 || beSL < targetSL) targetSL = beSL;
                  }
                  if(InpBP_TrailDistR > 0.0 && floatDist >= riskDist * (InpBP_BETriggerR > 0.0 ? InpBP_BETriggerR : 0.8))
                  {
                     double trSL = NormPrice(curPrice + riskDist * InpBP_TrailDistR);
                     if(targetSL == 0.0 || trSL < targetSL) targetSL = trSL;
                  }
                  if((curSL == 0.0 || targetSL < curSL - minStep) && (targetSL - curPrice) > stopLevel + tickSize)
                  {
                     trade.PositionModify(ticket, targetSL, curTP);
                  }
               }
            }
         }
      }
      return;
   }
   double beTriggerUSD = InpBETriggerIDR / InpKursIDR; // default: 25000 / 18000 = $1.3889 USD
   double beLockUSD    = InpBELockIDR    / InpKursIDR; // default: 20000 / 18000 = $1.1111 USD
   double trailDistUSD = InpTrailingIDR  / InpKursIDR; // default: 9000  / 18000 = $0.5000 USD

   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      if(posInfo.SelectByIndex(i))
      {
         if(posInfo.Magic() == InpMagic && posInfo.Symbol() == _Symbol)
         {
            ulong ticket = posInfo.Ticket();
            double openPrice = posInfo.PriceOpen();
            double curPrice  = posInfo.PriceCurrent();
            double curSL     = posInfo.StopLoss();
            double curTP     = posInfo.TakeProfit();
            ENUM_POSITION_TYPE type = posInfo.PositionType();

            // 1. ATURAN BE LOCK: Floating >= Rp 25.000 ($1.39) -> Lock SL ke +Rp 20.000 ($1.11)
            if(InpUseBELock)
            {
               if(type == POSITION_TYPE_BUY)
               {
                  double floatUSD = curPrice - openPrice;
                  if(floatUSD >= beTriggerUSD)
                  {
                     double lockSL = openPrice + beLockUSD;
                     if(curSL < lockSL - 0.02)
                     {
                        if(trade.PositionModify(ticket, lockSL, curTP))
                        {
                           g_beLocked = true;
                           g_statusText = "[BE+] TERKUNCI (+Rp 20.000)";
                           Print("[BE LOCK M1] Buy Floating +Rp ", DoubleToString(floatUSD * InpKursIDR, 0), " -> SL dikunci ke +Rp ", InpBELockIDR, " @", lockSL);
                        }
                     }
                  }
                  if(g_beLocked && curPrice <= (openPrice + beLockUSD))
                  {
                     trade.PositionClose(ticket);
                     Print("[BE LOCK VIRTUAL M1] Buy ditutup di level profit BE+ ", curPrice);
                     g_beLocked = false;
                     return;
                  }
               }
               else if(type == POSITION_TYPE_SELL)
               {
                  double floatUSD = openPrice - curPrice;
                  if(floatUSD >= beTriggerUSD)
                  {
                     double lockSL = openPrice - beLockUSD;
                     if(curSL == 0.0 || curSL > lockSL + 0.02)
                     {
                        if(trade.PositionModify(ticket, lockSL, curTP))
                        {
                           g_beLocked = true;
                           g_statusText = "[BE+] TERKUNCI (+Rp 20.000)";
                           Print("[BE LOCK M1] Sell Floating +Rp ", DoubleToString(floatUSD * InpKursIDR, 0), " -> SL dikunci ke +Rp ", InpBELockIDR, " @", lockSL);
                        }
                     }
                  }
                  if(g_beLocked && curPrice >= (openPrice - beLockUSD))
                  {
                     trade.PositionClose(ticket);
                     Print("[BE LOCK VIRTUAL M1] Sell ditutup di level profit BE+ ", curPrice);
                     g_beLocked = false;
                     return;
                  }
               }
            }

            // 2. TRAILING STOP LANJUTAN (Aktif setelah profit dikunci)
            if(InpUseTrailingTrail && g_beLocked)
            {
               if(type == POSITION_TYPE_BUY)
               {
                  if(g_peakPrice == 0.0 || curPrice > g_peakPrice)
                     g_peakPrice = curPrice;

                  double profitDistance = g_peakPrice - openPrice;
                  if(profitDistance >= (beLockUSD + trailDistUSD))
                  {
                     double newSL = g_peakPrice - trailDistUSD;
                     if(curPrice <= newSL)
                     {
                        trade.PositionClose(ticket);
                        Print("[TRAILING M1] Buy ditutup oleh Trailing Stop di ", curPrice);
                        g_peakPrice = 0.0;
                        g_trailingActive = false;
                        return;
                     }
                     if(newSL > curSL + 0.05)
                     {
                        trade.PositionModify(ticket, newSL, curTP);
                        g_activeTrailSL = newSL;
                        g_trailingActive = true;
                     }
                  }
               }
               else if(type == POSITION_TYPE_SELL)
               {
                  if(g_peakPrice == 0.0 || curPrice < g_peakPrice)
                     g_peakPrice = curPrice;

                  double profitDistance = openPrice - g_peakPrice;
                  if(profitDistance >= (beLockUSD + trailDistUSD))
                  {
                     double newSL = g_peakPrice + trailDistUSD;
                     if(curPrice >= newSL)
                     {
                        trade.PositionClose(ticket);
                        Print("[TRAILING M1] Sell ditutup oleh Trailing Stop di ", curPrice);
                        g_peakPrice = 0.0;
                        g_trailingActive = false;
                        return;
                     }
                     if(curSL == 0.0 || newSL < curSL - 0.05)
                     {
                        trade.PositionModify(ticket, newSL, curTP);
                        g_activeTrailSL = newSL;
                        g_trailingActive = true;
                     }
                  }
               }
            }
         }
      }
   }
}

//===================== EXPIRED RULE (15 BARS) =====================
void CheckExpiry()
{
   if(HasOpenPosition()) return;
   if(g_orderBar < 0)
   {
      if(HasPendingOrder())
         DeleteMyPendings("Bersihkan Pending Tertinggal");
      return;
   }

   int currentBar = Bars(_Symbol, PERIOD_CURRENT);
   if(currentBar - g_orderBar >= InpExpiryBars)
   {
      DeleteMyPendings("Batas Waktu Order Habis (" + IntegerToString(InpExpiryBars) + " Bars)");
   }
}

//===================== VISUAL CHART: KOTAK & TRAILING LINE =====================
void DrawChartVisuals()
{
   if(!InpDrawVisualChart) return;

   if(g_hasBox && g_atap > 0 && g_lantai > 0)
   {
      string boxName = PREFIX_BOX + "Zone";
      if(ObjectFind(0, boxName) < 0)
      {
         ObjectCreate(0, boxName, OBJ_RECTANGLE, 0, g_lantaiTime, g_atap, TimeCurrent(), g_lantai);
         ObjectSetInteger(0, boxName, OBJPROP_COLOR, C'30,58,138');
         ObjectSetInteger(0, boxName, OBJPROP_BGCOLOR, C'15,23,42');
         ObjectSetInteger(0, boxName, OBJPROP_FILL, true);
         ObjectSetInteger(0, boxName, OBJPROP_BACK, true);
         ObjectSetInteger(0, boxName, OBJPROP_WIDTH, 1);
      }
      else
      {
         ObjectSetDouble(0, boxName, OBJPROP_PRICE, 0, g_atap);
         ObjectSetDouble(0, boxName, OBJPROP_PRICE, 1, g_lantai);
         ObjectSetInteger(0, boxName, OBJPROP_TIME, 0, g_lantaiTime);
         ObjectSetInteger(0, boxName, OBJPROP_TIME, 1, TimeCurrent() + PeriodSeconds() * 3);
      }
   }

   string lineName = PREFIX_LINE + "SL";
   if(HasOpenPosition() && (g_trailingActive || g_beLocked))
   {
      double showSL = g_activeTrailSL;
      for(int i = PositionsTotal() - 1; i >= 0; i--)
      {
         if(posInfo.SelectByIndex(i) && posInfo.Magic() == InpMagic && posInfo.Symbol() == _Symbol)
         {
            showSL = posInfo.StopLoss();
            break;
         }
      }

      if(showSL > 0)
      {
         if(ObjectFind(0, lineName) < 0)
         {
            ObjectCreate(0, lineName, OBJ_HLINE, 0, 0, showSL);
            ObjectSetInteger(0, lineName, OBJPROP_COLOR, C'234,179,8');
            ObjectSetInteger(0, lineName, OBJPROP_STYLE, STYLE_DASH);
            ObjectSetInteger(0, lineName, OBJPROP_WIDTH, 1);
         }
         else
         {
            ObjectSetDouble(0, lineName, OBJPROP_PRICE, 0, showSL);
         }
      }
   }
   else
   {
      ObjectDelete(0, lineName);
   }
}

//===================== GLASSMORPHIC DASHBOARD HUD =====================
ENUM_BASE_CORNER GetCorner()
{
   switch(InpHUDPosition)
   {
      case HUD_TOP_LEFT:     return CORNER_LEFT_UPPER;
      case HUD_BOTTOM_LEFT:  return CORNER_LEFT_LOWER;
      case HUD_TOP_RIGHT:    return CORNER_RIGHT_UPPER;
      case HUD_BOTTOM_RIGHT: return CORNER_RIGHT_LOWER;
   }
   return CORNER_LEFT_UPPER;
}

void CreateLabel(string name, int x, int y, string text, color clr, int fontSize = 9, bool isBold = false)
{
   string fullName = PREFIX_GUI + name;
   if(ObjectFind(0, fullName) < 0)
   {
      ObjectCreate(0, fullName, OBJ_LABEL, 0, 0, 0);
      ObjectSetInteger(0, fullName, OBJPROP_SELECTABLE, false);
   }
   ObjectSetInteger(0, fullName, OBJPROP_CORNER, GetCorner());
   ObjectSetInteger(0, fullName, OBJPROP_XDISTANCE, x);
   ObjectSetInteger(0, fullName, OBJPROP_YDISTANCE, y);
   ObjectSetString(0, fullName, OBJPROP_TEXT, text);
   ObjectSetString(0, fullName, OBJPROP_FONT, isBold ? "Segoe UI Bold" : "Segoe UI");
   ObjectSetInteger(0, fullName, OBJPROP_FONTSIZE, fontSize);
   ObjectSetInteger(0, fullName, OBJPROP_COLOR, clr);
}

void UpdateHUD()
{
   if(!InpShowHUD) return;

   ENUM_BASE_CORNER corner = GetCorner();
   int bgX = 20;
   int bgY = 30;
   int bgW = 345;
   int bgH = 180;
   
   if(corner == CORNER_RIGHT_UPPER || corner == CORNER_RIGHT_LOWER)
      bgX = 370;

   int labelX = bgX + 15;
   int labelY = bgY + 12;
   int rowH   = 20;

   string bgName = PREFIX_GUI + "BG";
   if(ObjectFind(0, bgName) < 0)
   {
      ObjectCreate(0, bgName, OBJ_RECTANGLE_LABEL, 0, 0, 0);
      ObjectSetInteger(0, bgName, OBJPROP_SELECTABLE, false);
   }
   ObjectSetInteger(0, bgName, OBJPROP_CORNER, corner);
   ObjectSetInteger(0, bgName, OBJPROP_XDISTANCE, bgX);
   ObjectSetInteger(0, bgName, OBJPROP_YDISTANCE, bgY);
   ObjectSetInteger(0, bgName, OBJPROP_XSIZE, bgW);
   ObjectSetInteger(0, bgName, OBJPROP_YSIZE, bgH);
   ObjectSetInteger(0, bgName, OBJPROP_BGCOLOR, C'15,23,42');
   ObjectSetInteger(0, bgName, OBJPROP_BORDER_TYPE, BORDER_FLAT);
   ObjectSetInteger(0, bgName, OBJPROP_COLOR, C'59,130,246');

   CreateLabel("H1", labelX, labelY, "[KAFX] POLA N - MESIN UANG JAJAN v7.3", C'56,189,248', 10, true);

   string modeStr = "Mode   : M1 SCALPER (Tight $0.5 - $2.0)";
   CreateLabel("L1", labelX, labelY + rowH * 1, modeStr, clrWhite, 9);

   double balUSD = AccountInfoDouble(ACCOUNT_BALANCE);
   string balStr = StringFormat("Saldo  : $%.2f  (~Rp %s)", balUSD, DoubleToString(balUSD * InpKursIDR, 0));
   CreateLabel("L2", labelX, labelY + rowH * 2, balStr, C'34,197,94', 9, true);

   string sesStr = IsTimeAllowed() ? "Sesi   : [AKTIF] London / New York Session" : "Sesi   : [OFF] Jam Rollover Subuh (Spread Tinggi)";
   color sesClr  = IsTimeAllowed() ? C'34,197,94' : C'239,68,68';
   CreateLabel("L3", labelX, labelY + rowH * 3, sesStr, sesClr, 9);

   string posStr = HasOpenPosition() ? (posInfo.PositionType() == POSITION_TYPE_BUY ? "Status : [BUY] RUNNING POSISI" : "Status : [SELL] RUNNING POSISI") : (HasPendingOrder() ? "Status : [PENDING] ORDER TERPASANG" : "Status : [STANDBY] MENUNGGU SETUP");
   color posClr  = HasOpenPosition() ? C'250,204,21' : (HasPendingOrder() ? C'56,189,248' : clrWhite);
   CreateLabel("L4", labelX, labelY + rowH * 4, posStr, posClr, 9);

   double spanUSD = g_hasBox ? (g_atap - g_lantai) : 0.0;
   string spanStr = StringFormat("Kotak  : $%.2f  (~Rp %s)", spanUSD, DoubleToString(spanUSD * InpKursIDR, 0));
   CreateLabel("L5", labelX, labelY + rowH * 5, spanStr, clrWhite, 9);

   double pnlToday = GetTodayPnL();
   color pnlClr = (pnlToday >= 0) ? C'34,197,94' : C'239,68,68';
   string pnlStr = StringFormat("Hari Ini: %s$%.2f  (%sRp %s)", 
      (pnlToday >= 0 ? "+" : "-"), MathAbs(pnlToday), 
      (pnlToday >= 0 ? "+" : "-"), DoubleToString(MathAbs(pnlToday) * InpKursIDR, 0));
   CreateLabel("L6", labelX, labelY + rowH * 6, pnlStr, pnlClr, 9, true);

   string trailStatus = g_beLocked ? "[TERKUNCI] BE+ Rp 20.000 Aman" : (g_trailingActive ? "[AKTIF] Trailing Mengekor" : "[STANDBY] Belum Menyentuh Floating 25k");
   color trailClr = g_beLocked ? C'34,197,94' : (g_trailingActive ? C'250,204,21' : clrGray);
   CreateLabel("L7", labelX, labelY + rowH * 7, "Lock   : " + trailStatus, trailClr, 8);
}

//===================== EVENT HANDLERS MT5 =====================
int OnInit()
{
   trade.SetExpertMagicNumber(InpMagic);
   trade.SetMarginMode();
   trade.SetTypeFillingBySymbol(_Symbol);

   g_atap            = 0.0;
   g_lantai          = 0.0;
   g_atapTime        = 0;
   g_lantaiTime      = 0;
   g_lastBoxHighTime = 0;
   g_lastBoxLowTime  = 0;
   g_orderBar        = -1;
   g_hasBox          = false;
   g_peakPrice       = 0.0;
   g_beLocked        = false;
   g_trailingActive  = false;
   g_activeTrailSL   = 0.0;
   g_statusText      = "STANDBY";

   Print("[KAFX M1] Expert Advisor Pola N v7.3 Initialized. SL: Rp ", InpSL_IDR, " | Span: $", InpMinSpanUSD, "-$", InpMaxSpanUSD);
   return INIT_SUCCEEDED;
}

void OnDeinit(const int reason)
{
   ObjectsDeleteAll(0, PREFIX_GUI);
   ObjectsDeleteAll(0, PREFIX_BOX);
   ObjectsDeleteAll(0, PREFIX_LINE);
   Comment("");
}

void OnTick()
{
   if(!HasOpenPosition())
   {
      g_peakPrice = 0.0;
      g_beLocked = false;
      g_trailingActive = false;
      g_activeTrailSL = 0.0;
   }

   CheckOCO();
   UpdateSwings();
   CheckExpiry();
   TryPlaceOrder();
   ManageActivePositions();
   
   DrawChartVisuals();
   UpdateHUD();
}
//+------------------------------------------------------------------+
